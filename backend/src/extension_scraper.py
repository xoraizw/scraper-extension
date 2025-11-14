"""
Simplified scraper for Chrome extension - no AI analysis, no proxy support.
"""
import asyncio
import logging
import logging.handlers
import time
from pathlib import Path
from typing import Dict, Any, Optional

from .config_manager import ConfigManager
from .twitter_session import TwitterSession
from .playwright_scraper import PlaywrightScraper
from .progress_manager import ProgressManager


class ExtensionScraper:
    """Simplified scraper specifically for the Chrome extension."""
    
    def __init__(self, config_path: str = "config.ini"):
        self.config_manager = ConfigManager(config_path)
        self.logger = self._setup_logging()
        
        self.twitter_session: Optional[TwitterSession] = None
        self.playwright_scraper: Optional[PlaywrightScraper] = None
        self.progress_manager: Optional[ProgressManager] = None
        
        self.is_running = False
        self.scraped_tweets = []
        self.session_stats = {
            'start_time': None,
            'end_time': None,
            'tweets_scraped': 0,
            'errors_encountered': 0
        }
        
        self._initialize_components()
    
    def _setup_logging(self) -> logging.Logger:
        """Setup logging with console and file handlers."""
        logging_settings = self.config_manager.get_logging_settings()
        
        # Setup root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(getattr(logging, logging_settings['level']))
        root_logger.handlers.clear()
        
        # Console handler with UTF-8 encoding for Windows
        import sys
        console_handler = logging.StreamHandler(sys.stdout)
        # Handle Unicode errors gracefully on Windows
        console_handler.stream.reconfigure(encoding='utf-8', errors='replace') if hasattr(console_handler.stream, 'reconfigure') else None
        console_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)
        
        # File handler (if enabled)
        if logging_settings['log_to_file']:
            log_file = Path(logging_settings['log_file'])
            log_file.parent.mkdir(parents=True, exist_ok=True)
            
            file_handler = logging.handlers.RotatingFileHandler(
                log_file,
                maxBytes=logging_settings['max_log_size'],
                backupCount=logging_settings['backup_count'],
                encoding='utf-8'  # UTF-8 encoding for log files
            )
            file_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
            )
            file_handler.setFormatter(file_formatter)
            root_logger.addHandler(file_handler)
            print(f"File logging enabled: {log_file.absolute()}")
        
        logger = logging.getLogger('extension_scraper')
        return logger
    
    def _initialize_components(self) -> None:
        """Initialize Twitter session and progress manager (no AI/proxy)."""
        try:
            credentials = self.config_manager.get_twitter_credentials()
            
            if not credentials.get('username'):
                self.logger.error("No Twitter account configured in config.ini")
                raise RuntimeError("Please configure a Twitter account in [TWITTER] section")
            
            username = credentials['username']
            email = credentials['email']
            password = credentials['password']
            
            self.twitter_session = TwitterSession(
                username=username,
                email=email,
                password=password,
                twitter_settings={}
            )
            self.logger.info(f"Initialized Twitter session for @{username}")
            
            self.progress_manager = ProgressManager()
            self.logger.info("Initialized progress manager")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize components: {str(e)}")
            raise
    
    async def login(self) -> bool:
        """Login to Twitter."""
        try:
            if not self.twitter_session:
                self.logger.error("Twitter session not initialized")
                return False
            
            if self.playwright_scraper is None:
                creds = self.twitter_session.get_credentials()
                
                # Initialize Playwright scraper WITHOUT proxy
                self.playwright_scraper = PlaywrightScraper(
                    username=creds['username'],
                    password=creds['password'],
                    email=creds['email'],
                    scraping_config=self.config_manager.get_scraping_settings(),
                    timeout_config=self.config_manager.get_timeout_settings(),
                    proxy_config=None,  # No proxy for extension
                    progress_manager=self.progress_manager
                )
                
                if not await self.playwright_scraper.initialize():
                    self.logger.error("Failed to initialize Playwright browser")
                    return False
                
                if await self.playwright_scraper.login():
                    self.twitter_session.mark_logged_in()
                    self.logger.info("Successfully logged in with Playwright")
                    return True
                else:
                    self.logger.error("Login failed")
                    return False
            else:
                if self.twitter_session.is_logged_in:
                    return True
                else:
                    return await self.playwright_scraper.login()
            
        except Exception as e:
            self.logger.error(f"Login failed: {str(e)}")
            return False
    
    async def scrape_home_timeline(self, max_tweets: Optional[int] = None, 
                                   home_timeline_calls_per_session: Optional[int] = None,
                                   existing_tweet_ids: Optional[set] = None) -> Dict[str, Any]:
        """
        Scrape tweets from the user's home timeline.
        
        Args:
            max_tweets: Maximum number of unique tweets to scrape (default from config)
            home_timeline_calls_per_session: Number of HomeTimeline API calls before ending session
            existing_tweet_ids: Set of tweet IDs already collected in previous sessions (for uniqueness)
            
        Returns:
            Dict containing tweets and metadata
        """
        scraping_settings = self.config_manager.get_scraping_settings()
        max_tweets = max_tweets or scraping_settings.get('max_tweets_per_session', 1000)
        
        self.session_stats['start_time'] = time.time()
        self.is_running = True
        
        try:
            # Ensure logged in
            if not self.playwright_scraper or not self.twitter_session or not self.twitter_session.is_logged_in:
                if not await self.login():
                    raise RuntimeError("Failed to login before scraping")
            
            if not self.playwright_scraper:
                raise RuntimeError("Playwright scraper not initialized")
            
            self.logger.info(f"Starting home timeline scraping (max: {max_tweets} unique tweets)")
            
            # Scrape home timeline
            scrape_result = await self.playwright_scraper.scrape_home_timeline(
                max_tweets=max_tweets,
                home_timeline_calls_per_session=home_timeline_calls_per_session,
                existing_tweet_ids=existing_tweet_ids
            )
            
            if 'error' in scrape_result:
                self.logger.error(f"Scraping error: {scrape_result['error']}")
                return scrape_result
            
            tweets = scrape_result.get('tweets', [])
            self.scraped_tweets.extend(tweets)
            self.session_stats['tweets_scraped'] += len(tweets)
            
            result = {
                'tweets': tweets,
                'tweet_count': len(tweets),
                'scraped_at': time.time(),
                'elapsed_time': scrape_result.get('elapsed_time', 0)
            }
            
            self.logger.info(f"Home timeline scraping completed: {len(tweets)} tweets retrieved")
            return result
            
        except Exception as e:
            self.logger.error(f"Home timeline scraping failed: {str(e)}")
            self.session_stats['errors_encountered'] += 1
            return {'error': str(e), 'tweets': []}
        finally:
            self.is_running = False
            self.session_stats['end_time'] = time.time()
    
    def get_session_stats(self) -> Dict[str, Any]:
        """Get current session statistics."""
        stats = self.session_stats.copy()
        
        if stats['start_time'] and stats['end_time']:
            stats['duration'] = stats['end_time'] - stats['start_time']
        elif stats['start_time']:
            stats['duration'] = time.time() - stats['start_time']
        
        if self.twitter_session:
            stats['session_info'] = self.twitter_session.get_session_info()
        
        return stats
    
    async def close_browser(self) -> None:
        """Close browser between sessions (keeps playwright instance for reuse)."""
        try:
            if self.playwright_scraper:
                await self.playwright_scraper.close_browser()
            self.logger.info("Browser closed for session break")
        except Exception as e:
            self.logger.error(f"Failed to close browser: {str(e)}")
    
    async def reopen_browser(self) -> bool:
        """Reopen browser for next session (reuses playwright instance)."""
        try:
            if self.playwright_scraper:
                return await self.playwright_scraper.reopen_browser()
            return False
        except Exception as e:
            self.logger.error(f"Failed to reopen browser: {str(e)}")
            return False
    
    async def cleanup(self) -> None:
        """Cleanup resources."""
        try:
            if self.playwright_scraper:
                await self.playwright_scraper.cleanup()
            
            self.logger.info("Cleanup completed")
            
        except Exception as e:
            self.logger.error(f"Cleanup failed: {str(e)}")

