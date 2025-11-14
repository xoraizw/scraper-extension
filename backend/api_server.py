"""
Flask API server for Chrome Extension Twitter/X scraper.
Provides REST API endpoints for scraping control and data management.
"""
import asyncio
import json
import logging
import threading
import sys
import time
from datetime import datetime
from typing import Dict, Any, Optional
from flask import Flask, request, jsonify
from flask_cors import CORS

# Configure UTF-8 encoding for Windows console
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except:
        pass  # Ignore if reconfigure not available

from src.extension_scraper import ExtensionScraper


# Initialize Flask app
app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": ["chrome-extension://*", "http://localhost:*"]}})

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import session manager
from src.session_manager import SessionManager

# Global state management
scraper_state = {
    'status': 'idle',  # idle, running, waiting_next_session, completed, error
    'progress': {
        'tweets_scraped': 0,
        'max_tweets': 0,
        'percentage': 0
    },
    'error_message': None,
    'start_time': None,
    'end_time': None,
    'scraped_data': [],
    'scraper_instance': None,
    'scraping_thread': None,
    'session_manager': None,
    'session_mode_enabled': False
}


def create_scraper() -> ExtensionScraper:
    """Create a new scraper instance."""
    try:
        return ExtensionScraper(config_path='config.ini')
    except Exception as e:
        logger.error(f"Failed to create scraper: {e}")
        raise


def run_session_based_scraping(max_posts: int, exclude_retweets: bool, exclude_replies: bool):
    """Run session-based scraping to avoid rate limits."""
    global scraper_state
    
    try:
        # Get session settings
        scraper = create_scraper()
        session_settings = scraper.config_manager.get_session_settings()
        
        # Initialize session manager
        session_manager = SessionManager(
            tweets_per_session=session_settings['tweets_per_session'],
            total_target=session_settings['total_target_tweets'],
            delay_min=session_settings['session_delay_min'],
            delay_max=session_settings['session_delay_max'],
            max_sessions=session_settings['max_sessions']
        )
        scraper_state['session_manager'] = session_manager
        scraper_state['session_mode_enabled'] = True
        scraper_state['start_time'] = datetime.now().isoformat()
        scraper_state['progress']['max_tweets'] = session_settings['total_target_tweets']
        scraper_state['scraper_instance'] = scraper
        
        # Determine session end method
        session_end_method = session_settings.get('session_end_method', 'tweets').lower()
        
        if session_end_method == 'api_calls':
            logger.info(f"Starting session-based scraping: {session_settings['home_timeline_calls_per_session']} HomeTimeline calls/session, target: {session_settings['total_target_tweets']} tweets")
            max_tweets_per_session = None  # No tweet limit, use API call limit instead
            home_timeline_calls_per_session = session_settings.get('home_timeline_calls_per_session')
        else:  # Default to 'tweets'
            logger.info(f"Starting session-based scraping: {session_settings['tweets_per_session']} tweets/session, target: {session_settings['total_target_tweets']}")
            max_tweets_per_session = session_settings['tweets_per_session']
            home_timeline_calls_per_session = None  # No API call limit, use tweet limit instead
        
        # Track tweet IDs across ALL sessions to prevent duplicates
        global_tweet_ids = set()
        
        # Run async scraping sessions
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        session_number = 0
        while session_manager.can_start_new_session():
            session_number += 1
            
            # Reopen browser for this session (except first session which already has browser open)
            if session_number > 1:
                logger.info("Reopening browser for new session...")
                reopened = loop.run_until_complete(scraper.reopen_browser())
                if not reopened:
                    logger.error("Failed to reopen browser - aborting")
                    scraper_state['status'] = 'error'
                    scraper_state['error_message'] = 'Failed to reopen browser'
                    break
                
                # Verify login after reopening (cookies should be loaded automatically)
                if not scraper.playwright_scraper or not scraper.playwright_scraper.is_logged_in:
                    logger.info("Not logged in after reopening - attempting login...")
                    login_success = loop.run_until_complete(scraper.login())
                    if not login_success:
                        logger.error("Failed to login after reopening browser - aborting")
                        scraper_state['status'] = 'error'
                        scraper_state['error_message'] = 'Failed to login after reopening browser'
                        break
            
            logger.info(f"=" * 60)
            logger.info(f"STARTING SESSION {session_number}/{session_settings['max_sessions']}")
            if session_end_method == 'api_calls':
                logger.info(f"Session end method: API calls ({home_timeline_calls_per_session} calls)")
            else:
                logger.info(f"Session end method: Tweets ({max_tweets_per_session} unique tweets)")
                logger.info(f"   Tracking {len(global_tweet_ids)} existing tweet IDs from previous sessions")
            logger.info(f"=" * 60)
            
            scraper_state['status'] = 'running'
            session_manager.start_session(session_number)
            
            # Run scraping for this session
            # Pass global_tweet_ids so scraper knows which tweets are already collected
            # This ensures each session collects unique tweets only
            result = loop.run_until_complete(
                scraper.scrape_home_timeline(
                    max_tweets=max_tweets_per_session,
                    home_timeline_calls_per_session=home_timeline_calls_per_session,
                    existing_tweet_ids=global_tweet_ids.copy() if session_end_method == 'tweets' else set()
                )
            )
            
            if 'error' in result:
                scraper_state['status'] = 'error'
                scraper_state['error_message'] = result['error']
                logger.error(f"Session {session_number} failed: {result['error']}")
                break
            
            tweets = result.get('tweets', [])
            
            # Apply filters
            filtered_tweets = tweets
            if exclude_retweets:
                filtered_tweets = [t for t in filtered_tweets if not t.get('is_retweet', False)]
            if exclude_replies:
                filtered_tweets = [t for t in filtered_tweets if not t.get('is_reply', False)]
            
            # Format and add to accumulated data (with duplicate prevention)
            duplicates_skipped = 0
            for tweet in filtered_tweets:
                tweet_id = tweet.get('id', '')
                
                # Skip if this tweet was already collected in a previous session
                if tweet_id in global_tweet_ids:
                    duplicates_skipped += 1
                    logger.debug(f"Skipping duplicate tweet ID: {tweet_id}")
                    continue
                
                # Mark this tweet as seen
                global_tweet_ids.add(tweet_id)
                
                formatted_tweet = {
                    'id': tweet_id,
                    'text': tweet.get('text', ''),
                    'author': {
                        'display_name': tweet.get('user', {}).get('display_name', ''),
                        'username': tweet.get('user', {}).get('username', ''),
                        'profile_url': f"https://twitter.com/{tweet.get('user', {}).get('username', '')}"
                    },
                    'images': [media.get('url', '') for media in tweet.get('media', []) if media.get('type') == 'photo'],
                    'videos': [media.get('video_url', '') for media in tweet.get('media', []) if media.get('type') == 'video' and media.get('video_url')],
                    'reactions': {
                        'likes': tweet.get('metrics', {}).get('favorite_count', 0),
                        'retweets': tweet.get('metrics', {}).get('retweet_count', 0),
                        'replies': tweet.get('metrics', {}).get('reply_count', 0),
                        'views': tweet.get('metrics', {}).get('view_count', 0)
                    },
                    'post_url': f"https://twitter.com/{tweet.get('user', {}).get('username', '')}/status/{tweet_id}",
                    'timestamp': tweet.get('created_at', ''),
                    'is_retweet': tweet.get('is_retweet', False),
                    'is_reply': tweet.get('is_reply', False)
                }
                scraper_state['scraped_data'].append(formatted_tweet)
            
            # Log duplicate statistics
            unique_tweets_added = len(filtered_tweets) - duplicates_skipped
            if duplicates_skipped > 0:
                logger.info(f"Skipped {duplicates_skipped} duplicate tweets in session {session_number}")
            
            # Complete session (with actual unique tweet count)
            session = session_manager.complete_session(unique_tweets_added)
            logger.info(f"Session {session_number} completed: {unique_tweets_added} unique tweets added ({duplicates_skipped} duplicates skipped) in {session.duration_seconds}s")
            
            # Update progress
            scraper_state['progress']['tweets_scraped'] = session_manager.total_tweets_collected
            
            # Check if done
            if session_manager.is_target_reached():
                scraper_state['status'] = 'completed'
                scraper_state['end_time'] = datetime.now().isoformat()
                logger.info(f"Target reached! Total: {session_manager.total_tweets_collected} unique tweets across {len(session_manager.sessions)} sessions")
                logger.info(f"Total tweet IDs tracked (no duplicates): {len(global_tweet_ids)}")
                # Close browser before final cleanup
                logger.info("Closing browser after final session...")
                loop.run_until_complete(scraper.close_browser())
                break
            
            # Close browser after session (before waiting for next session)
            logger.info("Closing browser after session completion...")
            loop.run_until_complete(scraper.close_browser())
            
            # Wait for next session
            if session.next_session_delay:
                logger.info(f"Waiting {session.next_session_delay} minutes until next session...")
                scraper_state['status'] = 'waiting_next_session'
                
                # Wait in smaller chunks to allow status checking
                wait_seconds = session.next_session_delay * 60
                waited = 0
                while waited < wait_seconds and scraper_state['status'] != 'error':
                    sleep_time = min(5, wait_seconds - waited)
                    time.sleep(sleep_time)
                    waited += sleep_time
        
        # Final cleanup
        if scraper_state['status'] != 'error':
            scraper_state['status'] = 'completed'
            scraper_state['end_time'] = datetime.now().isoformat()
            logger.info(f"=" * 60)
            logger.info(f"SESSION-BASED SCRAPING COMPLETED")
            logger.info(f"Total unique tweets collected: {len(global_tweet_ids)}")
            logger.info(f"Total tweets in scraped_data: {len(scraper_state['scraped_data'])}")
            logger.info(f"Sessions completed: {len(session_manager.sessions)}")
            logger.info(f"=" * 60)
        
        loop.run_until_complete(scraper.cleanup())
        loop.close()
        
        logger.info(f"All sessions completed! Total: {session_manager.total_tweets_collected} tweets")
        
    except Exception as e:
        scraper_state['status'] = 'error'
        scraper_state['error_message'] = str(e)
        scraper_state['end_time'] = datetime.now().isoformat()
        logger.error(f"Session-based scraping failed: {e}", exc_info=True)
    finally:
        scraper_state['scraping_thread'] = None


def run_scraping_task(max_posts: int, exclude_retweets: bool, exclude_replies: bool):
    """Run scraping in a separate thread (legacy single-session mode)."""
    global scraper_state
    
    # Check if session mode is enabled
    try:
        temp_scraper = create_scraper()
        session_settings = temp_scraper.config_manager.get_session_settings()
        if session_settings['enable_session_mode']:
            logger.info("Session mode enabled - using multi-session scraping")
            return run_session_based_scraping(max_posts, exclude_retweets, exclude_replies)
    except:
        pass  # Fall back to single session
    
    try:
        scraper_state['status'] = 'running'
        scraper_state['start_time'] = datetime.now().isoformat()
        scraper_state['error_message'] = None
        scraper_state['progress']['max_tweets'] = max_posts
        
        # Create scraper instance
        scraper = create_scraper()
        scraper_state['scraper_instance'] = scraper
        
        # Get session settings for session end method (even in single-session mode)
        session_settings = scraper.config_manager.get_session_settings()
        session_end_method = session_settings.get('session_end_method', 'tweets').lower()
        
        # Determine parameters based on session end method
        if session_end_method == 'api_calls':
            max_tweets_for_session = None  # No tweet limit
            home_timeline_calls_for_session = session_settings.get('home_timeline_calls_per_session')
            logger.info(f"Single-session mode: Ending after {home_timeline_calls_for_session} HomeTimeline API calls")
        else:  # Default to 'tweets'
            max_tweets_for_session = max_posts
            home_timeline_calls_for_session = None  # No API call limit
            logger.info(f"Single-session mode: Ending after {max_posts} tweets")
        
        # Run async scraping
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        result = loop.run_until_complete(
            scraper.scrape_home_timeline(
                max_tweets=max_tweets_for_session,
                home_timeline_calls_per_session=home_timeline_calls_for_session
            )
        )
        
        if 'error' in result:
            scraper_state['status'] = 'error'
            scraper_state['error_message'] = result['error']
            logger.error(f"Scraping failed: {result['error']}")
        else:
            tweets = result.get('tweets', [])
            
            # Apply filters if requested
            filtered_tweets = tweets
            if exclude_retweets:
                filtered_tweets = [t for t in filtered_tweets if not t.get('is_retweet', False)]
            if exclude_replies:
                filtered_tweets = [t for t in filtered_tweets if not t.get('is_reply', False)]
            
            # Format tweets for export
            formatted_tweets = []
            for tweet in filtered_tweets:
                formatted_tweet = {
                    'id': tweet.get('id', ''),
                    'text': tweet.get('text', ''),
                    'author': {
                        'display_name': tweet.get('user', {}).get('display_name', ''),
                        'username': tweet.get('user', {}).get('username', ''),
                        'profile_url': f"https://twitter.com/{tweet.get('user', {}).get('username', '')}"
                    },
                    'images': [media.get('url', '') for media in tweet.get('media', []) if media.get('type') == 'photo'],
                    'videos': [media.get('video_url', '') for media in tweet.get('media', []) if media.get('type') == 'video' and media.get('video_url')],
                    'reactions': {
                        'likes': tweet.get('metrics', {}).get('favorite_count', 0),
                        'retweets': tweet.get('metrics', {}).get('retweet_count', 0),
                        'replies': tweet.get('metrics', {}).get('reply_count', 0),
                        'views': tweet.get('metrics', {}).get('view_count', 0)
                    },
                    'post_url': f"https://twitter.com/{tweet.get('user', {}).get('username', '')}/status/{tweet.get('id', '')}",
                    'timestamp': tweet.get('created_at', ''),
                    'is_retweet': tweet.get('is_retweet', False),
                    'is_reply': tweet.get('is_reply', False)
                }
                formatted_tweets.append(formatted_tweet)
            
            scraper_state['scraped_data'] = formatted_tweets
            scraper_state['progress']['tweets_scraped'] = len(formatted_tweets)
            scraper_state['status'] = 'completed'
            logger.info(f"Scraping completed: {len(formatted_tweets)} tweets collected")
        
        scraper_state['end_time'] = datetime.now().isoformat()
        
        # Cleanup
        loop.run_until_complete(scraper.cleanup())
        loop.close()
        
    except Exception as e:
        scraper_state['status'] = 'error'
        scraper_state['error_message'] = str(e)
        scraper_state['end_time'] = datetime.now().isoformat()
        logger.error(f"Scraping task failed: {e}", exc_info=True)
    finally:
        scraper_state['scraping_thread'] = None


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({'status': 'ok', 'message': 'API server is running'}), 200


@app.route('/api/scrape/start', methods=['POST'])
def start_scraping():
    """
    Start scraping the home timeline.
    
    Request body:
    {
        "max_posts": 1000,
        "exclude_retweets": false,
        "exclude_replies": false
    }
    """
    global scraper_state
    
    # Check if already running
    if scraper_state['status'] == 'running':
        return jsonify({
            'error': 'Scraping already in progress',
            'status': scraper_state['status']
        }), 400
    
    try:
        data = request.get_json() or {}
        max_posts = data.get('max_posts', 1000)
        exclude_retweets = data.get('exclude_retweets', False)
        exclude_replies = data.get('exclude_replies', False)
        
        # Validate parameters
        if max_posts < 1 or max_posts > 10000:
            return jsonify({'error': 'max_posts must be between 1 and 10000'}), 400
        
        logger.info(f"Starting scraping: max_posts={max_posts}, exclude_retweets={exclude_retweets}, exclude_replies={exclude_replies}")
        
        # Reset state
        scraper_state['scraped_data'] = []
        scraper_state['progress'] = {
            'tweets_scraped': 0,
            'max_tweets': max_posts,
            'percentage': 0
        }
        
        # Start scraping in background thread
        thread = threading.Thread(
            target=run_scraping_task,
            args=(max_posts, exclude_retweets, exclude_replies),
            daemon=True
        )
        thread.start()
        scraper_state['scraping_thread'] = thread
        
        return jsonify({
            'message': 'Scraping started',
            'status': 'running',
            'max_posts': max_posts
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to start scraping: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/scrape/status', methods=['GET'])
def get_status():
    """
    Get current scraping status and progress with LIVE tweet count and session info.
    
    Returns:
    {
        "status": "running|waiting_next_session|completed|error|idle",
        "progress": {
            "tweets_scraped": 123,
            "max_tweets": 1000,
            "percentage": 12.3
        },
        "session_info": {
            "enabled": true,
            "current_session": 3,
            "total_sessions": 5,
            "tweets_this_session": 70,
            "next_session_in_seconds": 450,
            "session_history": [...]
        },
        "start_time": "2025-11-07T10:30:00",
        "end_time": "2025-11-07T10:45:00",
        "error_message": null
    }
    """
    global scraper_state
    
    # Get live tweet count if scraping is in progress
    if scraper_state['status'] == 'running' and scraper_state['scraper_instance']:
        try:
            scraper = scraper_state['scraper_instance']
            # Get actual scraped tweets count from the PlaywrightScraper (where tweets are during scraping)
            if hasattr(scraper, 'playwright_scraper') and scraper.playwright_scraper:
                if hasattr(scraper.playwright_scraper, 'all_tweets'):
                    live_count = len(scraper.playwright_scraper.all_tweets)
                    # In session mode, this is just current session count
                    if scraper_state['session_manager']:
                        # Don't overwrite total, just track current session
                        pass
                    else:
                        scraper_state['progress']['tweets_scraped'] = live_count
        except Exception as e:
            logger.debug(f"Could not get live tweet count: {e}")
    
    # Get session info if session mode is enabled
    session_info = None
    if scraper_state['session_mode_enabled'] and scraper_state['session_manager']:
        session_mgr = scraper_state['session_manager']
        session_status = session_mgr.get_status()
        
        # Get current session tweets (live count during active session)
        current_session_tweets = 0
        if scraper_state['status'] == 'running' and scraper_state['scraper_instance']:
            try:
                scraper = scraper_state['scraper_instance']
                if hasattr(scraper, 'playwright_scraper') and scraper.playwright_scraper:
                    if hasattr(scraper.playwright_scraper, 'all_tweets'):
                        current_session_tweets = len(scraper.playwright_scraper.all_tweets)
            except:
                pass
        
        session_info = {
            'enabled': True,
            'current_session': len(session_status['session_history']) + (1 if scraper_state['status'] == 'running' else 0),
            'total_sessions_completed': session_status['sessions_completed'],
            'tweets_this_session': current_session_tweets,
            'total_tweets_collected': session_status['total_tweets_collected'],
            'target_tweets': session_status['total_target'],
            'next_session_in_seconds': session_status['next_session_in_seconds'],
            'is_target_reached': session_status['is_target_reached'],
            'session_history': session_status['session_history']
        }
        
        # Update overall progress to show total across all sessions
        scraper_state['progress']['tweets_scraped'] = session_status['total_tweets_collected']
    
    # Calculate percentage
    if scraper_state['progress']['max_tweets'] > 0:
        percentage = (scraper_state['progress']['tweets_scraped'] / 
                     scraper_state['progress']['max_tweets']) * 100
        scraper_state['progress']['percentage'] = round(percentage, 1)
    
    return jsonify({
        'status': scraper_state['status'],
        'progress': scraper_state['progress'],
        'session_info': session_info,
        'start_time': scraper_state['start_time'],
        'end_time': scraper_state['end_time'],
        'error_message': scraper_state['error_message']
    }), 200


@app.route('/api/scrape/stop', methods=['POST'])
def stop_scraping():
    """Stop ongoing scraping."""
    global scraper_state
    
    if scraper_state['status'] != 'running':
        return jsonify({'error': 'No scraping in progress'}), 400
    
    try:
        # Note: Graceful stopping is complex with threads + async
        # For now, we just mark it as stopped
        scraper_state['status'] = 'stopped'
        scraper_state['end_time'] = datetime.now().isoformat()
        
        logger.info("Scraping stop requested")
        
        return jsonify({
            'message': 'Scraping stopped',
            'tweets_scraped': scraper_state['progress']['tweets_scraped']
        }), 200
        
    except Exception as e:
        logger.error(f"Failed to stop scraping: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/data/export', methods=['GET'])
def export_data():
    """
    Export scraped data as JSON with metadata and summary.
    
    Returns:
    {
        "metadata": {
            "platform": "twitter",
            "captured_at": "2025-11-07T10:30:00Z",
            "scraping_started": "2025-11-07T10:00:00Z",
            "scraping_completed": "2025-11-07T10:30:00Z",
            "scraping_duration_seconds": 1800
        },
        "posts": [...],
        "summary": {
            "total_tweets_scraped": 1000,
            "tweets_with_images": 350,
            "tweets_with_videos": 50,
            "retweets": 100,
            "replies": 200
        }
    }
    """
    global scraper_state
    
    try:
        posts = scraper_state['scraped_data']
        start_time = scraper_state['start_time']
        end_time = scraper_state['end_time'] or datetime.now().isoformat()
        
        # Calculate summary statistics
        total_tweets = len(posts)
        tweets_with_images = len([p for p in posts if p.get('images')])
        tweets_with_videos = len([p for p in posts if p.get('videos')])
        retweets = len([p for p in posts if p.get('is_retweet', False)])
        replies = len([p for p in posts if p.get('is_reply', False)])
        
        # Calculate duration
        duration_seconds = None
        if start_time and end_time:
            try:
                from datetime import datetime
                start_dt = datetime.fromisoformat(start_time)
                end_dt = datetime.fromisoformat(end_time)
                duration_seconds = int((end_dt - start_dt).total_seconds())
            except:
                pass
        
        export_data = {
            'metadata': {
                'platform': 'twitter',
                'captured_at': end_time,
                'scraping_started': start_time,
                'scraping_completed': end_time,
                'scraping_duration_seconds': duration_seconds,
                'session_mode_used': scraper_state.get('session_mode_enabled', False)
            },
            'posts': posts,
            'summary': {
                'total_tweets_scraped': total_tweets,
                'tweets_with_images': tweets_with_images,
                'tweets_with_videos': tweets_with_videos,
                'retweets': retweets,
                'replies': replies,
                'original_tweets': total_tweets - retweets - replies
            }
        }
        
        # Add session history if session mode was used
        if scraper_state.get('session_manager'):
            session_mgr = scraper_state['session_manager']
            export_data['session_history'] = {
                'sessions_completed': len(session_mgr.sessions),
                'sessions': session_mgr.get_session_history()
            }
        
        # DEBUG: Log first tweet user data to help diagnose issues
        if posts:
            first_tweet = posts[0]
            author = first_tweet.get('author', {})
            logger.info(f"Exporting {total_tweets} tweets - First author: username='{author.get('username', 'EMPTY')}', display_name='{author.get('display_name', 'EMPTY')}'")
        
        return jsonify(export_data), 200
        
    except Exception as e:
        logger.error(f"Failed to export data: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/data/clear', methods=['DELETE'])
def clear_data():
    """Clear all scraped data."""
    global scraper_state
    
    try:
        scraper_state['scraped_data'] = []
        scraper_state['status'] = 'idle'
        scraper_state['progress'] = {
            'tweets_scraped': 0,
            'max_tweets': 0,
            'percentage': 0
        }
        scraper_state['error_message'] = None
        scraper_state['start_time'] = None
        scraper_state['end_time'] = None
        
        logger.info("Scraped data cleared")
        
        return jsonify({'message': 'Data cleared successfully'}), 200
        
    except Exception as e:
        logger.error(f"Failed to clear data: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/data/count', methods=['GET'])
def get_data_count():
    """Get count of scraped posts."""
    global scraper_state
    
    return jsonify({
        'count': len(scraper_state['scraped_data']),
        'status': scraper_state['status']
    }), 200


if __name__ == '__main__':
    logger.info("Starting Twitter/X Scraper API Server...")
    logger.info("Server running on http://localhost:5000")
    logger.info("API Endpoints:")
    logger.info("  POST   /api/scrape/start  - Start scraping")
    logger.info("  GET    /api/scrape/status - Get scraping status")
    logger.info("  POST   /api/scrape/stop   - Stop scraping")
    logger.info("  GET    /api/data/export   - Export scraped data")
    logger.info("  DELETE /api/data/clear    - Clear scraped data")
    logger.info("  GET    /api/health        - Health check")
    
    app.run(host='127.0.0.1', port=5000, debug=False, threaded=True)

