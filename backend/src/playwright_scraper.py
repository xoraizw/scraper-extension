import asyncio
import logging
import json
import time
import random
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Any
import urllib.parse
from playwright.async_api import async_playwright, Page, Response, Browser, BrowserContext
from .exceptions import PageLoadError
from .decorators import retry_on_network_error

try:
    import jmespath  # type: ignore
except ImportError:
    jmespath = None  # type: ignore


class PlaywrightScraper:
    def __init__(self, username: str, password: str, email: str, scraping_config: Dict, timeout_config: Dict, proxy_config: Optional[Dict] = None, progress_manager=None):
        self.username = username
        self.password = password
        self.email = email
        self.proxy_config = proxy_config
        self.progress_manager = progress_manager
        self.logger = logging.getLogger(__name__)
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None 
        self.scraped_tweet_ids = set()
        self.all_tweets = []
        self.user_data = None
        self.captured_requests = []
        self.cookies_file = "playwright_cookies.json"
        self.is_logged_in = False     
        self.current_username = None
        self.start_time: Optional[float] = None
        self.scroll_delay_min = scraping_config['scroll_delay_min']
        self.scroll_delay_max = scraping_config['scroll_delay_max']
        self.max_scroll_attempts = scraping_config['max_scroll_attempts']
        self.scroll_attempts_without_new = 0
        self.max_attempts_without_new = scraping_config['max_attempts_without_new']
        self.max_tweets_per_session = None
        self.overlap_threshold = scraping_config['overlap_detection_threshold']
        self.home_timeline_calls_count = 0
        self.home_timeline_calls_per_session = None
        self.timeouts = timeout_config
        self.manual_login_timeout = timeout_config.get('manual_login_timeout', 300)  # Default 5 minutes
        
        self.logger.info("Playwright scraper initialized")
    
    async def initialize(self): 
        try:
            self.playwright = await async_playwright().start()
            
            browser_args = {
                'headless': False, 
                'args': [
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-background-timer-throttling',
                    '--disable-backgrounding-occluded-windows',
                    '--disable-renderer-backgrounding',
                ]
            }
            
            if self.proxy_config and self.proxy_config.get('enable_proxy_rotation'):
                proxy_list = self.proxy_config.get('proxies', [])
                if proxy_list:
                    proxy_str = proxy_list[0]
                    parts = proxy_str.split(':')
                    if len(parts) == 4:
                        host, port, username, password = parts
                        browser_args['proxy'] = {
                            'server': f'http://{host}:{port}',
                            'username': username,
                            'password': password
                        }
                        self.logger.info(f"Using proxy: {username}@{host}:{port}")
                        self.logger.info("Note: First connection through proxy may take 30-60 seconds...")
            
            self.browser = await self.playwright.chromium.launch(**browser_args)
            
            self.context = await self.browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                locale='en-US',
                timezone_id='America/New_York'
            )
            
            cookies_loaded = False
            if Path(self.cookies_file).exists():
                try:
                    cookies_data = json.loads(Path(self.cookies_file).read_text())
                    if cookies_data:  
                        await self.context.add_cookies(cookies_data)
                        self.logger.info("Loaded saved cookies - will skip login")
                        self.is_logged_in = True 
                        cookies_loaded = True
                except Exception as e:
                    self.logger.warning(f"Failed to load cookies: {e}")
            
            if not cookies_loaded:
                self.logger.info("No saved cookies found - will need to login")
            
            self.page = await self.context.new_page()
            
            
            self.page.on("response", self._intercept_response)
            
            self.logger.info("Playwright browser initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize Playwright: {e}")
            return False
    
    async def _intercept_response(self, response: Response):
        try:
            
            if response.request.resource_type in ["xhr", "fetch"]:
                url = response.url
                
                if 'graphql' in url.lower() or 'api.twitter.com' in url or 'api.x.com' in url:
                    # Log ALL API calls for debugging
                    if '/' in url:
                        parts = url.split('/')
                        for i, part in enumerate(parts):
                            if 'graphql' in part.lower() and i + 1 < len(parts):
                                operation = parts[i + 1].split('?')[0]
                                self.logger.info(f"[API] Detected GraphQL call: {operation}")
                                break
                    
                    # Also log if it's a .json endpoint
                    if url.endswith('.json'):
                        endpoint_name = url.split('/')[-1]
                        self.logger.debug(f"[JSON] Endpoint: {endpoint_name}")
                
                
                if any(endpoint in url for endpoint in [
                    'UserByScreenName',
                    'UserTweets',
                    'TweetDetail',
                    'TweetResultByRestId',
                    'SearchTimeline',
                    'SearchAdaptive',
                    'HomeTimeline',
                    'HomeLatestTimeline',
                    'ForYou',
                    'Following'
                ]):
                    try:
                        data = await response.json()
                        self.captured_requests.append({
                            'url': url,
                            'data': data,
                            'timestamp': time.time()
                        })
                        
                        
                        if 'UserByScreenName' in url:
                            self.logger.info("Parsing UserByScreenName response")
                            self._parse_user_data(data)
                        elif 'UserTweets' in url:
                            self.logger.info("Parsing UserTweets response")
                            self._parse_tweets_from_timeline(data)
                        elif 'SearchTimeline' in url or 'SearchAdaptive' in url:
                            self.logger.info("Parsing Search response")
                            self._parse_tweets_from_timeline(data)
                        elif any(endpoint in url for endpoint in ['HomeTimeline', 'HomeLatestTimeline', 'ForYou', 'Following']):
                            # Increment HomeTimeline API call counter
                            self.home_timeline_calls_count += 1
                            self.logger.info(f"Parsing Home Timeline response (call #{self.home_timeline_calls_count})")
                            
                            # Check if session limit reached
                            if self.home_timeline_calls_per_session and self.home_timeline_calls_count >= self.home_timeline_calls_per_session:
                                self.logger.info(f"HomeTimeline call limit reached: {self.home_timeline_calls_count}/{self.home_timeline_calls_per_session}")
                            
                            # DEBUG: Save response for analysis (remove in production)
                            if self.logger.level == logging.DEBUG:
                                import json
                                debug_file = f"debug_home_timeline_{int(time.time())}.json"
                                with open(debug_file, 'w', encoding='utf-8') as f:
                                    json.dump(data, f, indent=2)
                                self.logger.debug(f"Saved raw response to {debug_file}")
                            self._parse_tweets_from_timeline(data)
                        elif 'TweetResultByRestId' in url or 'TweetDetail' in url:
                            self.logger.info("Parsing TweetDetail response")
                            self._parse_single_tweet(data)
                            
                    except Exception as e:
                        self.logger.warning(f"Failed to parse response from {url[:100]}: {e}")
                        
        except Exception as e:
            self.logger.debug(f"Error in response interceptor: {e}")
    
    def _parse_user_data(self, data: Dict):
        if not jmespath:
            self.logger.warning("jmespath not available, skipping user data parsing")
            return
            
        try:
            
            user_result = jmespath.search('data.user.result', data)
            if user_result:
                legacy = user_result.get('legacy', {})
                self.user_data = {
                    'id': user_result.get('rest_id', ''),
                    'username': legacy.get('screen_name', ''),
                    'display_name': legacy.get('name', ''),
                    'bio': legacy.get('description', ''),
                    'followers_count': legacy.get('followers_count', 0),
                    'following_count': legacy.get('friends_count', 0),
                    'tweet_count': legacy.get('statuses_count', 0),
                    'verified': user_result.get('is_blue_verified', False) or legacy.get('verified', False),
                    'profile_image_url': legacy.get('profile_image_url_https', ''),
                    'profile_banner_url': legacy.get('profile_banner_url', ''),
                    'created_at': legacy.get('created_at', ''),
                    'location': legacy.get('location', ''),
                    'url': legacy.get('url', ''),
                }
                self.logger.info(f"Captured user data: @{self.user_data['username']} ({self.user_data['followers_count']} followers)")
        except Exception as e:
            self.logger.error(f"Error parsing user data: {e}")
    
    def _parse_tweets_from_timeline(self, data: Dict):
        if not jmespath:
            self.logger.warning("jmespath not available, skipping tweet parsing")
            return
            
        try:
            self.logger.debug(f"Parsing timeline data structure...")
            
            # Try all known timeline instruction paths
            instructions = jmespath.search('data.user.result.timeline_v2.timeline.instructions', data)
            if not instructions:
                instructions = jmespath.search('data.user.result.timeline.timeline.instructions', data)
            if not instructions:
                instructions = jmespath.search('data.search_by_raw_query.search_timeline.timeline.instructions', data)
            if not instructions:
                instructions = jmespath.search('data.threaded_conversation_with_injections_v2.instructions', data)
            
            # NEW: Try home timeline paths (Twitter changed their API structure)
            if not instructions:
                instructions = jmespath.search('data.home.home_timeline_urt.instructions', data)
            if not instructions:
                # Try without 'urt' suffix
                instructions = jmespath.search('data.home.home_timeline.instructions', data)
            
            if not instructions:
                self.logger.warning("No timeline instructions found in any known format")
                self.logger.debug(f"Available data keys: {list(data.get('data', {}).keys()) if 'data' in data else 'no data key'}")
                # Log the structure for debugging
                if 'data' in data and 'home' in data.get('data', {}):
                    home_data = data['data']['home']
                    home_keys = list(home_data.keys())
                    self.logger.debug(f"Home timeline keys: {home_keys}")
                    
                    # Try to find instructions in nested structures
                    for key in home_keys:
                        if 'timeline' in key.lower():
                            timeline_data = home_data[key]
                            if isinstance(timeline_data, dict) and 'instructions' in timeline_data:
                                self.logger.info(f"Found instructions under data.home.{key}")
                                instructions = timeline_data['instructions']
                                break
                            elif isinstance(timeline_data, dict):
                                # Check one more level deep
                                sub_keys = list(timeline_data.keys())
                                self.logger.debug(f"Sub-keys under {key}: {sub_keys}")
                                for sub_key in sub_keys:
                                    if 'instructions' in sub_key.lower() or isinstance(timeline_data.get(sub_key), list):
                                        self.logger.info(f"Found instructions under data.home.{key}.{sub_key}")
                                        instructions = timeline_data.get(sub_key)
                                        break
                
                # If still no instructions found, return
                if not instructions:
                    return
            
            self.logger.debug(f"Found {len(instructions)} instructions")
            
            for instruction in instructions:
                instruction_type = instruction.get('type')
                self.logger.debug(f"Processing instruction type: {instruction_type}")
                
                if instruction_type == 'TimelineAddEntries':
                    entries = instruction.get('entries', [])
                    self.logger.info(f"Found {len(entries)} entries in timeline")
                    
                    tweet_count = 0
                    skipped_entries = []
                    all_entry_ids = []
                    for entry in entries:
                        entry_id = entry.get('entryId', '')
                        all_entry_ids.append(entry_id)
                        
                        if any(skip_type in entry_id for skip_type in ['cursor-', 'who-to-follow', 'profile-conversation']):
                            skipped_entries.append(entry_id)
                            continue
                        
                        tweet_result = jmespath.search('content.itemContent.tweet_results.result', entry)
                        if tweet_result:
                            # DEBUG: Save first tweet structure for analysis (ALWAYS save to help debugging)
                            if len(self.all_tweets) == 0:
                                import json
                                try:
                                    with open('debug_tweet_structure.json', 'w', encoding='utf-8') as f:
                                        json.dump(tweet_result, f, indent=2)
                                    self.logger.info("[OK] Saved first tweet structure to debug_tweet_structure.json for analysis")
                                except Exception as e:
                                    self.logger.warning(f"Could not save debug tweet structure: {e}")
                            
                            parsed_tweet = self._extract_tweet_data(tweet_result)
                            tweet_id = parsed_tweet.get('id') if parsed_tweet else None
                            if parsed_tweet and tweet_id:
                                if tweet_id not in self.scraped_tweet_ids:
                                    if not hasattr(self, 'existing_tweet_ids') or tweet_id not in self.existing_tweet_ids:
                                        self.all_tweets.append(parsed_tweet)
                                        self.scraped_tweet_ids.add(tweet_id)
                                        tweet_count += 1
                    
                    if tweet_count > 0:
                        self.logger.info(f"Extracted {tweet_count} tweets from this batch")
                    else:
                        self.logger.warning(f"No tweets extracted from {len(entries)} entries")
                        if all_entry_ids:
                            self.logger.debug(f"All entry IDs: {all_entry_ids[:10]}")
                        if skipped_entries:
                            self.logger.debug(f"Skipped entry IDs: {skipped_entries[:5]}")  
                                
        except Exception as e:
            self.logger.error(f"Error parsing timeline tweets: {e}", exc_info=True)
    
    def _parse_single_tweet(self, data: Dict):
        if not jmespath:
            return
            
        try:
            tweet_result = jmespath.search('data.tweetResult.result', data)
            if tweet_result:
                parsed_tweet = self._extract_tweet_data(tweet_result)
                tweet_id = parsed_tweet.get('id') if parsed_tweet else None
                
                if parsed_tweet and tweet_id and tweet_id not in self.scraped_tweet_ids:
                    if not hasattr(self, 'existing_tweet_ids') or tweet_id not in self.existing_tweet_ids:
                        self.all_tweets.append(parsed_tweet)
                        self.scraped_tweet_ids.add(tweet_id)
        except Exception as e:
            self.logger.error(f"Error parsing single tweet: {e}")
    
    def _extract_tweet_data(self, tweet_result: Dict) -> Optional[Dict[str, Any]]:
        try:
            
            if tweet_result.get('__typename') == 'TweetWithVisibilityResults':
                tweet_result = tweet_result.get('tweet', {})
            
            legacy = tweet_result.get('legacy', {})
            tweet_id = tweet_result.get('rest_id', '')
            
            # Try different paths to extract user data
            user_result = None
            user_core = {}
            user_legacy = {}
            
            # Path 1: Standard path (NEW Twitter API structure)
            if tweet_result.get('core', {}).get('user_results', {}).get('result'):
                user_result = tweet_result.get('core', {}).get('user_results', {}).get('result', {})
                user_core = user_result.get('core', {})  # NEW: name and screen_name are here!
                user_legacy = user_result.get('legacy', {})
            # Path 2: Direct user_results
            elif tweet_result.get('user_results', {}).get('result'):
                user_result = tweet_result.get('user_results', {}).get('result', {})
                user_core = user_result.get('core', {})
                user_legacy = user_result.get('legacy', {})
            # Path 3: Author field (newer structure)
            elif tweet_result.get('author'):
                user_result = tweet_result.get('author', {})
                user_core = user_result.get('core', {})
                user_legacy = user_result.get('legacy', {})
            # Path 4: Legacy user field (old API)
            elif legacy.get('user'):
                user_legacy = legacy.get('user', {})
                user_result = {'legacy': user_legacy}
                
            # Extract username and display_name from either core or legacy
            # NEW Twitter API has them in 'core', OLD API has them in 'legacy'
            username = user_core.get('screen_name', '') or user_legacy.get('screen_name', '')
            display_name = user_core.get('name', '') or user_legacy.get('name', '')
            
            # Debug logging
            if self.logger.level == logging.DEBUG and len(self.all_tweets) == 0:
                self.logger.debug(f"User core keys: {list(user_core.keys()) if user_core else 'None'}")
                self.logger.debug(f"User legacy keys: {list(user_legacy.keys())[:10] if user_legacy else 'None'}")
                self.logger.debug(f"Extracted username: '{username}'")
                self.logger.debug(f"Extracted display_name: '{display_name}'")
            
            
            media = []
            extended_entities = legacy.get('extended_entities', {})
            for media_item in extended_entities.get('media', []):
                media_info = {
                    'type': media_item.get('type', ''),
                    'url': media_item.get('media_url_https', ''),
                    'expanded_url': media_item.get('expanded_url', '')
                }
                if media_item.get('type') == 'video':
                    variants = media_item.get('video_info', {}).get('variants', [])
                    
                    video_variants = [v for v in variants if v.get('content_type') == 'video/mp4']
                    if video_variants:
                        media_info['video_url'] = max(video_variants, key=lambda x: x.get('bitrate', 0))['url']
                media.append(media_info)
            
            
            urls = []
            for url_entity in legacy.get('entities', {}).get('urls', []):
                urls.append({
                    'url': url_entity.get('url', ''),
                    'expanded_url': url_entity.get('expanded_url', ''),
                    'display_url': url_entity.get('display_url', '')
                })
            
            hashtags = [ht.get('text', '') for ht in legacy.get('entities', {}).get('hashtags', [])]
            
            
            # Build user data dict safely using extracted username and display_name
            user_data_dict = {
                'id': user_result.get('rest_id', '') if user_result else '',
                'username': username,  # From core or legacy
                'display_name': display_name,  # From core or legacy
                'followers_count': user_legacy.get('followers_count', 0),
                'following_count': user_legacy.get('friends_count', 0),
                'verified': (user_result.get('is_blue_verified', False) if user_result else False) or user_legacy.get('verified', False),
                'profile_image_url': user_legacy.get('profile_image_url_https', '') or user_result.get('avatar', {}).get('image_url', '') if user_result else '',
                'description': user_legacy.get('description', '') or user_result.get('profile_bio', {}).get('description', '') if user_result else ''
            }
            
            tweet_data = {
                'id': tweet_id,
                'text': legacy.get('full_text', ''),
                'full_text': legacy.get('full_text', ''),
                'created_at': legacy.get('created_at', ''),
                'user': user_data_dict,
                'metrics': {
                    'retweet_count': legacy.get('retweet_count', 0),
                    'favorite_count': legacy.get('favorite_count', 0),
                    'reply_count': legacy.get('reply_count', 0),
                    'quote_count': legacy.get('quote_count', 0),
                    'view_count': tweet_result.get('views', {}).get('count', 0)
                },
                'lang': legacy.get('lang', 'en'),
                'possibly_sensitive': legacy.get('possibly_sensitive', False),
                'is_retweet': legacy.get('retweeted', False),
                'is_reply': legacy.get('in_reply_to_status_id_str') is not None,
                'is_quote': legacy.get('is_quote_status', False),
                'hashtags': hashtags,
                'urls': urls,
                'media': media,
                'scraped_at': time.time()
            }
            
            return tweet_data
            
        except Exception as e:
            self.logger.debug(f"Error extracting tweet data: {e}")
            return None
    
    async def _human_like_click(self, element, description: str = "element"):
        """Click element with human-like mouse movement and timing."""
        try:
            # Scroll into view
            await element.scroll_into_view_if_needed()
            await asyncio.sleep(random.uniform(0.2, 0.4))
            
            # Get element position
            box = await element.bounding_box()
            if box:
                # Move to a random point within the element (more human-like)
                x = box['x'] + random.uniform(box['width'] * 0.3, box['width'] * 0.7)
                y = box['y'] + random.uniform(box['height'] * 0.3, box['height'] * 0.7)
                
                # Move mouse to the element
                await self.page.mouse.move(x, y)
                await asyncio.sleep(random.uniform(0.1, 0.3))
                
                # Click
                await self.page.mouse.click(x, y)
                self.logger.info(f"Human-like click on {description}")
            else:
                # Fallback to direct click
                await element.click()
                self.logger.info(f"Direct click on {description}")
                
        except Exception as e:
            self.logger.warning(f"Mouse movement failed, using direct click: {e}")
            await element.click()
    
    async def manual_login(self) -> bool:
        """Allow user to manually log in and save cookies."""
        try:
            self.logger.info("=" * 60)
            self.logger.info("MANUAL LOGIN MODE")
            self.logger.info("=" * 60)
            self.logger.info("A browser window will open. Please log in manually.")
            self.logger.info(f"You have {self.manual_login_timeout} seconds to complete login.")
            self.logger.info("Once you're on the home page, the scraper will detect it automatically.")
            self.logger.info("=" * 60)
            
            # Navigate to Twitter home (will redirect to login if not logged in)
            await self.page.goto('https://twitter.com/home', 
                               wait_until='domcontentloaded',
                               timeout=self.timeouts['page_load_timeout'])
            
            # Wait for user to manually log in
            start_time = time.time()
            while time.time() - start_time < self.manual_login_timeout:
                await asyncio.sleep(2)  # Check every 2 seconds
                
                current_url = self.page.url
                
                # Check if user successfully logged in
                success = False
                
                # Method 1: Check URL
                if 'home' in current_url.lower() and 'login' not in current_url and 'flow' not in current_url:
                    self.logger.info("[OK] Detected home page URL")
                    success = True
                
                # Method 2: Check for compose button
                if not success:
                    compose_button = await self.page.query_selector('[data-testid="SideNav_NewTweet_Button"]')
                    if compose_button:
                        self.logger.info("[OK] Detected compose button - logged in!")
                        success = True
                
                if success:
                    # Save cookies
                    cookies = await self.context.cookies()
                    Path(self.cookies_file).write_text(json.dumps(cookies, indent=2))
                    self.is_logged_in = True
                    self.logger.info("=" * 60)
                    self.logger.info(f"[OK][OK][OK] MANUAL LOGIN SUCCESSFUL! [OK][OK][OK]")
                    self.logger.info(f"Saved {len(cookies)} cookies to {self.cookies_file}")
                    self.logger.info("Next time, login will be automatic!")
                    self.logger.info("=" * 60)
                    return True
            
            # Timeout
            self.logger.error(f"Manual login timeout ({self.manual_login_timeout}s exceeded)")
            return False
            
        except Exception as e:
            self.logger.error(f"Manual login failed: {e}")
            return False
    
    async def login(self) -> bool:
        if not self.page or not self.context:
            raise RuntimeError("Browser not initialized")
        
        try:
            # Step 0: Try cookie-based login first
            if self.is_logged_in:
                self.logger.info("Already logged in with saved cookies - verifying...")
                
                try:
                    await self.page.goto('https://x.com/home', wait_until='domcontentloaded', timeout=self.timeouts['element_wait_timeout'])
                    
                    self.logger.info("Verifying cookies... (waiting for page to fully load)")
                    try:
                        await self.page.wait_for_selector('[data-testid="SideNav_NewTweet_Button"]', timeout=self.timeouts['cookie_verification_timeout'])
                        self.logger.info("[OK] Cookie login verified successfully")
                        return True
                    except:
                        current_url = self.page.url
                        if 'login' not in current_url and 'flow' not in current_url:
                            self.logger.info("[OK] Cookies valid (on home page)")
                            return True
                        else:
                            self.logger.warning("Cookies expired, need to login again")
                            self.is_logged_in = False
                except Exception as e:
                    self.logger.warning(f"Cookie verification failed: {e}, will try login")
                    self.is_logged_in = False
            
            self.logger.info("Attempting to login to Twitter (this may take 1-2 minutes)...")
            
            # Load login page
            self.logger.info("Loading login page...")
            await self.page.goto('https://twitter.com/i/flow/login', 
                               wait_until='networkidle', 
                               timeout=self.timeouts['page_load_timeout']) 
            
            await asyncio.sleep(self.timeouts['post_login_page_delay'])
            
            # Step 1: Initial username entry (human-like)
            try:
                self.logger.info("Step 1: Entering initial username (human-like typing)...")
                username_input = await self.page.wait_for_selector(
                    'input[autocomplete="username"]', 
                    timeout=self.timeouts['element_wait_timeout']
                )
                
                # Click the input field first (human-like)
                await self._human_like_click(username_input, "username field")
                await asyncio.sleep(random.uniform(0.3, 0.7))
                
                # Type with human-like delays between characters
                await username_input.type(self.username, delay=random.randint(50, 150))
                self.logger.info("Username typed")
                await asyncio.sleep(random.uniform(0.5, 1.0))
                
                # Find and click Next button with mouse
                next_button = await self.page.wait_for_selector('button:has-text("Next")')
                await self._human_like_click(next_button, "Next button")
                await asyncio.sleep(self.timeouts['post_click_delay'])
            except Exception as e:
                self.logger.warning(f"Failed initial username entry: {e}")
                await self.page.screenshot(path="login_error_step1.png")
                self.logger.info("Automated login failed at Step 1, falling back to manual login...")
                return await self.manual_login()
            
            # Step 2: Handle verification loop (email, phone, username challenges)
            max_verification_attempts = 5
            for attempt in range(max_verification_attempts):
                try:
                    self.logger.info(f"Verification check {attempt + 1}/{max_verification_attempts}...")
                    await asyncio.sleep(3)  # Wait for page transition
                    
                    # Check current URL to see if we're on home page
                    current_url = self.page.url
                    if 'home' in current_url or (not 'login' in current_url and not 'flow' in current_url):
                        self.logger.info("[OK] Reached home page! Skipping to password step...")
                        break
                    
                    # Check for password field (we've passed verification)
                    password_field = await self.page.query_selector('input[name="password"]')
                    if password_field:
                        self.logger.info("[OK] Password field found, verification complete")
                        break
                    
                    # Look for verification input field
                    verification_input = await self.page.query_selector('input[data-testid="ocfEnterTextTextInput"]')
                    if not verification_input:
                        # Try alternate selector
                        verification_input = await self.page.query_selector('input[type="text"]')
                    
                    if verification_input:
                        # Get the label text to know what Twitter is asking for
                        label_text = ""
                        try:
                            label = await self.page.query_selector('label span')
                            if label:
                                label_text = (await label.inner_text()).lower()
                        except:
                            pass
                        
                        # Determine what to enter based on the prompt
                        value_to_enter = ""
                        if 'email' in label_text:
                            self.logger.info("Twitter asking for EMAIL")
                            value_to_enter = self.email
                        elif 'phone' in label_text:
                            self.logger.warning("Twitter asking for PHONE - using email instead")
                            value_to_enter = self.email
                        elif 'username' in label_text:
                            self.logger.info("Twitter asking for USERNAME again")
                            value_to_enter = self.username
                        else:
                            # Default: try email first, it's most common
                            self.logger.info(f"Unknown verification prompt (label: '{label_text}'), trying EMAIL")
                            value_to_enter = self.email
                        
                        # Click field and type human-like
                        await self._human_like_click(verification_input, "verification field")
                        await asyncio.sleep(random.uniform(0.3, 0.6))
                        await verification_input.type(value_to_enter, delay=random.randint(50, 150))
                        await asyncio.sleep(random.uniform(0.5, 1.0))
                        
                        # Click Next button
                        next_button = await self.page.wait_for_selector('button:has-text("Next")', timeout=5000)
                        if next_button:
                            await self._human_like_click(next_button, "Next button (verification)")
                            self.logger.info("Verification submitted, waiting for next step...")
                            await asyncio.sleep(self.timeouts['post_click_delay'])
                    else:
                        self.logger.info("No verification prompt found, continuing...")
                        break
                        
                except Exception as e:
                    self.logger.info(f"Verification step {attempt + 1} completed or skipped: {e}")
                    break
            
            self.logger.info("Verification loop completed, proceeding to password...")  
            
            # Step 3: Enter password (human-like)
            try:
                self.logger.info("Step 3: Entering password (human-like typing)...")
                password_input = await self.page.wait_for_selector('input[name="password"]', timeout=self.timeouts['element_wait_timeout'])
                if not password_input:
                    raise Exception("Password input field not found")
                
                # Click password field first (human-like)
                await self._human_like_click(password_input, "password field")
                await asyncio.sleep(random.uniform(0.3, 0.7))
                
                # Type password with human-like delays
                await password_input.type(self.password, delay=random.randint(50, 150))
                self.logger.info("Password typed")
                await asyncio.sleep(random.uniform(0.5, 1.5))
                
                # Find and click Login button (human-like)
                login_button = await self.page.wait_for_selector('button[data-testid="LoginForm_Login_Button"]', timeout=self.timeouts['button_click_timeout'])
                if not login_button:
                    raise Exception("Login button not found")
                
                await self._human_like_click(login_button, "Login button")
                self.logger.info("Login button clicked, waiting for redirect...")
                await asyncio.sleep(self.timeouts['login_wait_delay'])
                
            except Exception as e:
                self.logger.warning(f"Failed to enter password: {e}")
                await self.page.screenshot(path="login_error_password.png")
                self.logger.info("Automated login failed at Step 3, falling back to manual login...")
                return await self.manual_login()
            
            # Step 4: Verify login success
            try:
                self.logger.info("Step 4: Verifying login success...")
                
                # Wait a bit for redirect
                await asyncio.sleep(5)
                
                current_url = self.page.url
                self.logger.info(f"Current URL: {current_url}")
                
                # Check if we're on home page or successfully logged in
                success = False
                
                # Method 1: Check URL
                if 'home' in current_url.lower() or ('twitter.com' in current_url and 'login' not in current_url and 'flow' not in current_url):
                    self.logger.info("[OK] URL indicates successful login")
                    success = True
                
                # Method 2: Check for home page elements
                if not success:
                    try:
                        # Look for compose button (indicates we're logged in)
                        compose_button = await self.page.query_selector('[data-testid="SideNav_NewTweet_Button"]')
                        if compose_button:
                            self.logger.info("[OK] Found compose button - login successful")
                            success = True
                    except:
                        pass
                
                # Method 3: Check we're NOT on login page anymore
                if not success:
                    if 'login' not in current_url and 'flow' not in current_url:
                        self.logger.info("[OK] Not on login page anymore - assuming success")
                        success = True
                
                if success:
                    self.is_logged_in = True
                    
                    # Save cookies for future sessions
                    cookies = await self.context.cookies()
                    Path(self.cookies_file).write_text(json.dumps(cookies, indent=2))
                    self.logger.info(f"[OK] Saved {len(cookies)} cookies to {self.cookies_file}")
                    self.logger.info("[OK][OK][OK] Successfully logged in to Twitter! [OK][OK][OK]")
                    return True
                else:
                    self.logger.warning(f"[FAIL] Automated login failed - still on: {current_url}")
                    await self.page.screenshot(path="login_failure.png")
                    # Fall back to manual login
                    self.logger.info("Falling back to MANUAL LOGIN mode...")
                    return await self.manual_login()
                    
            except Exception as e:
                self.logger.error(f"Error verifying login: {e}")
                # Try to save cookies anyway
                try:
                    cookies = await self.context.cookies()
                    if len(cookies) > 5:  # If we have cookies, probably logged in
                        Path(self.cookies_file).write_text(json.dumps(cookies, indent=2))
                        self.is_logged_in = True
                        self.logger.warning("Saved cookies despite error - assuming login successful")
                        return True
                except:
                    pass
                # Fall back to manual login
                self.logger.info("Falling back to MANUAL LOGIN mode after error...")
                return await self.manual_login()
                    
        except Exception as e:
            self.logger.error(f"Automated login error: {e}")
            # Fall back to manual login
            self.logger.info("Falling back to MANUAL LOGIN mode after exception...")
            try:
                return await self.manual_login()
            except Exception as manual_error:
                self.logger.error(f"Manual login also failed: {manual_error}")
                return False
    
    async def scrape_user_tweets(self, username: str, resume_from_tweet_id: Optional[str] = None, max_tweets_per_session: Optional[int] = None, existing_tweet_ids: Optional[set] = None) -> Dict[str, Any]:
        if not self.page:
            raise RuntimeError("Browser not initialized")
            
        try:
            self.current_username = username
            self.start_time = time.time()
            self.scraped_tweet_ids.clear()
            self.all_tweets.clear()
            self.user_data = None
            self.max_tweets_per_session = max_tweets_per_session
            self.existing_tweet_ids = existing_tweet_ids or set()  
            
            if resume_from_tweet_id:
                limit_info = f" (limit: {max_tweets_per_session} tweets)" if max_tweets_per_session else " (unlimited)"
                self.logger.info(f"Resuming scrape for @{username} from tweet {resume_from_tweet_id}{limit_info}")
                self.logger.info(f"   Tracking {len(self.existing_tweet_ids)} existing tweet IDs to avoid duplicates")
            else:
                limit_info = f" (limit: {max_tweets_per_session} tweets)" if max_tweets_per_session else " (unlimited)"
                self.logger.info(f"Starting scrape for @{username}{limit_info}")
            
            
            profile_url = f'https://twitter.com/{username}'
            await self.page.goto(profile_url, 
                               wait_until='domcontentloaded',
                               timeout=self.timeouts['page_load_timeout'])
            await asyncio.sleep(self.timeouts['post_navigation_delay'])
            
            
            try:
                error_element = await self.page.query_selector('text="This account doesn\'t exist"')
                if error_element:
                    self.logger.error(f"Account @{username} doesn't exist")
                    return {'error': 'Account not found', 'tweets': []}
            except:
                pass
            
            
            try:
                await self.page.wait_for_selector('[data-testid="tweet"]', timeout=self.timeouts['button_click_timeout'])
            except:
                self.logger.warning("No tweets found or page didn't load properly")
            
            
            await self._scroll_timeline(resume_from_tweet_id=resume_from_tweet_id, existing_tweet_ids=self.existing_tweet_ids)
            
            elapsed_time = time.time() - self.start_time
            self.logger.info(f"Scraping completed in {elapsed_time:.1f}s")
            self.logger.info(f"Total tweets collected: {len(self.all_tweets)}")
            
            return {
                'username': username,
                'user_data': self.user_data,
                'tweets': self.all_tweets,
                'tweet_count': len(self.all_tweets),
                'elapsed_time': elapsed_time
            }
            
        except Exception as e:
            self.logger.error(f"Error scraping user tweets: {e}")
            return {'error': str(e), 'tweets': self.all_tweets}
    
    def _prepare_scraping_session(self, username: Optional[str] = None, max_tweets: Optional[int] = None, 
                                  existing_tweet_ids: Optional[set] = None, 
                                  home_timeline_calls_per_session: Optional[int] = None) -> None:
        if username:
            self.current_username = username
        self.start_time = time.time()
        self.scraped_tweet_ids.clear()
        self.all_tweets.clear()
        self.user_data = None
        self.max_tweets_per_session = max_tweets
        self.existing_tweet_ids = existing_tweet_ids or set()
        self.home_timeline_calls_count = 0  # Reset counter for new session
        if home_timeline_calls_per_session is not None:
            self.home_timeline_calls_per_session = home_timeline_calls_per_session
    
    @retry_on_network_error(max_retries=3, delay=10.0, exceptions=(Exception,))
    async def _navigate_with_retry(self, url: str, max_retries: int = 3) -> bool:
        if not self.page:
            raise RuntimeError("Browser not initialized")
            
        self.logger.info(f"Navigating to URL...")
        
        try:
            await self.page.goto(url, 
                               wait_until='domcontentloaded',
                               timeout=self.timeouts['page_load_timeout'])
            await asyncio.sleep(self.timeouts['post_navigation_delay'])
            return True
        except Exception as e:
            self.logger.error(f"Failed to navigate to {url}")
            raise PageLoadError(f"Navigation failed: {e}") from e
    
    async def _wait_for_tweets(self, timeout: Optional[int] = None) -> bool:
        if not self.page:
            raise RuntimeError("Browser not initialized")
            
        timeout = timeout or self.timeouts['button_click_timeout']
        try:
            await self.page.wait_for_selector('[data-testid="tweet"]', timeout=timeout)
            self.logger.info("Search results loaded successfully")
            return True
        except Exception:
            self.logger.warning("No tweets found in search results")
            return False
    
    def _build_search_url(self, username: Optional[str] = None, since_date: Optional[str] = None, until_date: Optional[str] = None, query: Optional[str] = None, result_type: str = "live") -> str:
        
        if query:
            search_query = query
        elif username and since_date and until_date:
            search_query = f"from:{username} since:{since_date} until:{until_date}"
        elif username:
            search_query = f"from:{username}"
        else:
            raise ValueError("Must provide either query or username")
        
        encoded_query = urllib.parse.quote(search_query)
        return f"https://twitter.com/search?q={encoded_query}&src=typed_query&f={result_type}"
    
    async def scrape_user_tweets_by_search(self, username: str, since_date: str, until_date: str, 
                                           max_tweets_per_range: Optional[int] = None,
                                           existing_tweet_ids: Optional[set] = None) -> Dict[str, Any]:
        if not self.page:
            raise RuntimeError("Browser not initialized")
            
        try:
            self._prepare_scraping_session(username, max_tweets_per_range, existing_tweet_ids)
            
            self.logger.info(f"Starting SEARCH scrape for @{username}")
            self.logger.info(f"   Date range: {since_date} to {until_date}")
            limit_info = f" (limit: {max_tweets_per_range} tweets)" if max_tweets_per_range else " (unlimited)"
            self.logger.info(f"   {limit_info}")
            
            search_url = self._build_search_url(username=username, since_date=since_date, until_date=until_date)
            await self._navigate_with_retry(search_url)
            
            if not await self._wait_for_tweets():
                return {
                    'username': username,
                    'user_data': None,
                    'tweets': [],
                    'tweet_count': 0,
                    'elapsed_time': 0,
                    'date_range': {'since': since_date, 'until': until_date}
                }
            
            await self._scroll_timeline(resume_from_tweet_id=None, existing_tweet_ids=self.existing_tweet_ids)
            
            elapsed_time: float = time.time() - (self.start_time or 0)
            self.logger.info(f"Search scraping completed in {elapsed_time:.1f}s")
            self.logger.info(f"Total tweets collected from {since_date} to {until_date}: {len(self.all_tweets)}")
            
            return {
                'username': username,
                'user_data': self.user_data,
                'tweets': self.all_tweets,
                'tweet_count': len(self.all_tweets),
                'elapsed_time': elapsed_time,
                'date_range': {'since': since_date, 'until': until_date}
            }
            
        except Exception as e:
            self.logger.error(f"Error in search scraping: {e}")
            return {
                'error': str(e), 
                'tweets': self.all_tweets,
                'date_range': {'since': since_date, 'until': until_date}
            }
    
    async def search_tweets(self, query: str, max_tweets: Optional[int] = None, result_type: str = "Latest") -> Dict[str, Any]:
        if not self.page:
            raise RuntimeError("Browser not initialized")
            
        try:
            self._prepare_scraping_session(username=None, max_tweets=max_tweets, existing_tweet_ids=set())
            
            result_type_map = {
                "Latest": "live",
                "Top": "top",
                "Media": "image"
            }
            search_type = result_type_map.get(result_type, "live")
            
            self.logger.info(f"Starting KEYWORD search for: '{query}'")
            limit_info = f" (limit: {max_tweets} tweets)" if max_tweets else " (unlimited)"
            self.logger.info(f"   Result type: {result_type}{limit_info}")
            
            search_url = self._build_search_url(query=query, result_type=search_type)
            await self._navigate_with_retry(search_url)
            
            if not await self._wait_for_tweets():
                return {
                    'query': query,
                    'user_data': None,
                    'tweets': [],
                    'tweet_count': 0,
                    'elapsed_time': 0
                }
            
            await self._scroll_timeline(resume_from_tweet_id=None, existing_tweet_ids=set())
            
            elapsed_time: float = time.time() - (self.start_time or 0)
            self.logger.info(f"Search completed in {elapsed_time:.1f}s")
            self.logger.info(f"Total tweets collected for '{query}': {len(self.all_tweets)}")
            
            return {
                'query': query,
                'user_data': None,
                'tweets': self.all_tweets,
                'tweet_count': len(self.all_tweets),
                'elapsed_time': elapsed_time
            }
            
        except Exception as e:
            self.logger.error(f"Error in keyword search: {e}")
            return {
                'error': str(e), 
                'query': query,
                'tweets': self.all_tweets
            }
    
    async def scrape_home_timeline(self, max_tweets: Optional[int] = None, 
                                   home_timeline_calls_per_session: Optional[int] = None,
                                   existing_tweet_ids: Optional[set] = None) -> Dict[str, Any]:
        """Scrape tweets from the user's home timeline feed."""
        if not self.page:
            raise RuntimeError("Browser not initialized")
            
        try:
            self._prepare_scraping_session(username=None, max_tweets=max_tweets, 
                                          existing_tweet_ids=existing_tweet_ids or set(),
                                          home_timeline_calls_per_session=home_timeline_calls_per_session)
            
            self.logger.info(f"Starting HOME TIMELINE scraping")
            if home_timeline_calls_per_session:
                self.logger.info(f"   Session will end after {home_timeline_calls_per_session} HomeTimeline API calls")
            limit_info = f" (limit: {max_tweets} unique tweets)" if max_tweets else " (unlimited)"
            self.logger.info(f"   {limit_info}")
            if self.existing_tweet_ids:
                self.logger.info(f"   Tracking {len(self.existing_tweet_ids)} existing tweet IDs to ensure uniqueness")
            
            # Navigate to home timeline
            await self._navigate_with_retry('https://twitter.com/home')
            
            # Wait for tweets to load
            if not await self._wait_for_tweets():
                return {
                    'tweets': [],
                    'tweet_count': 0,
                    'elapsed_time': 0,
                    'error': 'No tweets found on home timeline'
                }
            
            # Scroll and collect tweets
            await self._scroll_timeline(resume_from_tweet_id=None, existing_tweet_ids=set())
            
            elapsed_time: float = time.time() - (self.start_time or 0)
            self.logger.info(f"Home timeline scraping completed in {elapsed_time:.1f}s")
            self.logger.info(f"Total tweets collected from home timeline: {len(self.all_tweets)}")
            
            return {
                'tweets': self.all_tweets,
                'tweet_count': len(self.all_tweets),
                'elapsed_time': elapsed_time
            }
            
        except Exception as e:
            self.logger.error(f"Error in home timeline scraping: {e}")
            return {
                'error': str(e),
                'tweets': self.all_tweets
            }
    
    async def _scroll_timeline(self, resume_from_tweet_id: Optional[str] = None, existing_tweet_ids: Optional[set] = None):
        if not self.page:
            raise RuntimeError("Browser not initialized")
            
        self.logger.info("Starting timeline scroll...")
        
        scroll_attempts = 0
        self.scroll_attempts_without_new = 0
        resume_point_found = False if resume_from_tweet_id else True
        existing_tweet_ids = existing_tweet_ids or set() 
        
        while scroll_attempts < self.max_scroll_attempts:
            scroll_attempts += 1
            tweets_before = len(self.all_tweets)
            
            
            # Scroll down
            await self.page.evaluate('window.scrollBy(0, window.innerHeight * 0.8)')
            
            # Wait a bit for content to start loading
            await asyncio.sleep(1.0)
            
            # Wait for network to settle (gives Twitter time to load new tweets)
            try:
                await self.page.wait_for_load_state('networkidle', timeout=5000)
            except:
                pass  # Timeout is okay, just continue
            
            # Additional delay as configured
            delay = random.uniform(self.scroll_delay_min, self.scroll_delay_max)
            await asyncio.sleep(delay)
            
            
            tweets_after = len(self.all_tweets)
            new_tweets = tweets_after - tweets_before
            
            
            if resume_from_tweet_id and not resume_point_found and existing_tweet_ids:
                overlap_count = sum(1 for tweet in self.all_tweets if tweet.get('id') in existing_tweet_ids)
                
                if overlap_count >= self.overlap_threshold:  
                    resume_point_found = True
                    self.logger.info(f"Found overlap zone! Detected {overlap_count} existing tweets")
                    self.logger.info(f"   Clearing {len(self.all_tweets)} tweets (duplicates + recent)...")
                    self.logger.info(f"   Now collecting OLDER tweets (before previous session)...")
                    
                    self.all_tweets.clear()
                    self.scraped_tweet_ids.clear()
                    
                    tweets_before = 0
                    tweets_after = 0
                    new_tweets = 0
                    self.scroll_attempts_without_new = 0
            
            # Count unique tweets (not in existing_tweet_ids)
            unique_tweets_count = sum(1 for tweet in self.all_tweets 
                                     if tweet.get('id') and tweet.get('id') not in self.existing_tweet_ids)
            
            if new_tweets > 0:
                if not resume_point_found:
                    self.logger.info(f"Scrolling to resume point... ({tweets_after} tweets checked)")
                else:
                    if self.max_tweets_per_session:
                        progress_pct = (unique_tweets_count / self.max_tweets_per_session) * 100
                        self.logger.info(f"Scroll {scroll_attempts}: +{new_tweets} NEW tweets (unique: {unique_tweets_count}/{self.max_tweets_per_session}, {progress_pct:.1f}%)")
                    else:
                        self.logger.info(f"Scroll {scroll_attempts}: +{new_tweets} NEW tweets (total: {tweets_after}, unique: {unique_tweets_count})")
                self.scroll_attempts_without_new = 0
            else:
                self.scroll_attempts_without_new += 1
                
                # Log when not finding new tweets
                if self.scroll_attempts_without_new % 10 == 0:
                    self.logger.info(f"No new tweets for {self.scroll_attempts_without_new} scrolls (will stop at {self.max_attempts_without_new})")
                
                if scroll_attempts >= 20 and len(self.all_tweets) == 0:
                    self.logger.error("Scrolled 20 times with 0 tweets extracted - tweet parsing is broken!")
                    self.logger.error("   Check the debug logs for skipped entry IDs")
                    break
                
                if not resume_point_found and self.scroll_attempts_without_new >= 100:
                    self.logger.warning(f"Scrolled 100 times without finding resume point - might not exist")
                    break
                elif resume_point_found and self.scroll_attempts_without_new >= self.max_attempts_without_new:
                    self.logger.info(f"No new tweets for {self.max_attempts_without_new} scrolls - stopping")
                    break
            
            # Check if HomeTimeline call limit reached (takes priority over tweet count)
            if self.home_timeline_calls_per_session and self.home_timeline_calls_count >= self.home_timeline_calls_per_session:
                self.logger.info(f"HomeTimeline call limit reached: {self.home_timeline_calls_count}/{self.home_timeline_calls_per_session}")
                self.logger.info(f"   Ending session with {len(self.all_tweets)} tweets collected")
                break
            
            # Check if unique tweet count limit reached
            # Only count tweets that are NOT in existing_tweet_ids (from previous sessions)
            # This ensures each session collects the specified number of UNIQUE tweets
            if self.max_tweets_per_session and unique_tweets_count >= self.max_tweets_per_session:
                self.logger.info(f"Session limit reached: {unique_tweets_count} unique tweets/{self.max_tweets_per_session} (total collected: {len(self.all_tweets)})")
                if resume_point_found:
                    self.logger.info(f"   Use resume in next session to continue from where we left off!")
                break
            
            
            is_at_bottom = await self.page.evaluate('''
                () => {
                    return window.innerHeight + window.scrollY >= document.body.scrollHeight - 100;
                }
            ''')
            
            # Only stop if at bottom AND exceeded max attempts without new tweets
            # Use config value instead of hardcoded 10
            if is_at_bottom and self.scroll_attempts_without_new >= self.max_attempts_without_new:
                self.logger.info(f"Reached bottom of timeline and no new tweets for {self.scroll_attempts_without_new} scrolls - stopping")
                break
            
            
            if scroll_attempts % 100 == 0:
                self.logger.info("Deep page refresh to trigger more tweet loading...")
                await self.page.evaluate('window.scrollTo(0, 0);')  
                await asyncio.sleep(self.timeouts['page_refresh_short_delay'])
                await self.page.evaluate('window.scrollTo(0, document.body.scrollHeight);') 
                await asyncio.sleep(self.timeouts['page_refresh_long_delay'])
            
            
            if scroll_attempts % 50 == 0:
                elapsed = (time.time() - self.start_time) if self.start_time is not None else 0
                rate = len(self.all_tweets) / elapsed if elapsed > 0 else 0
                self.logger.info(f"Progress: {len(self.all_tweets)} tweets in {elapsed:.0f}s ({rate:.1f} tweets/s)")
                
            if self.start_time is not None:
                elapsed_time: float = time.time() - self.start_time
                if elapsed_time > 600 and len(self.all_tweets) == 0:
                    self.logger.error("Been scrolling for 10 minutes with 0 tweets - stopping to prevent crash")
                    self.logger.error("   This usually means tweet extraction is broken")
                    break
        
        self.logger.info(f"Scrolling completed after {scroll_attempts} attempts")
    
    def _save_final_tweets(self, username: str):    
        if not self.all_tweets:
            self.logger.warning("No tweets to save")
            return
        
        try:
            data_dir = Path(f"data/{username}")
            data_dir.mkdir(parents=True, exist_ok=True)
            
            
            filename = data_dir / f"tweets_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            
            output_data = {
                'username': username,
                'user_data': self.user_data,
                'tweet_count': len(self.all_tweets),
                'scraped_at': datetime.now().isoformat(),
                'scraping_duration_seconds': (time.time() - self.start_time) if self.start_time is not None else 0,
                'tweets': self.all_tweets
            }
            
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(output_data, f, indent=2, ensure_ascii=False, default=str)
            
            self.logger.info(f"Saved {len(self.all_tweets)} tweets to {filename}")
            
        except Exception as e:
            self.logger.error(f"Error saving tweets: {e}")
    
    async def close_browser(self):
        """Close browser, context, and page but keep playwright instance for reuse."""
        try:
            # Save cookies before closing
            if self.context and self.is_logged_in:
                try:
                    cookies = await self.context.cookies()
                    if cookies:
                        Path(self.cookies_file).parent.mkdir(parents=True, exist_ok=True)
                        Path(self.cookies_file).write_text(json.dumps(cookies, indent=2))
                        self.logger.info("Saved cookies before closing browser")
                except Exception as e:
                    self.logger.warning(f"Failed to save cookies: {e}")
            
            if self.page:
                await self.page.close()
                self.page = None
            if self.context:
                await self.context.close()
                self.context = None
            if self.browser:
                await self.browser.close()
                self.browser = None
            
            self.logger.info("Browser closed (Playwright instance kept for reuse)")
        except Exception as e:
            self.logger.error(f"Error closing browser: {e}")
    
    async def reopen_browser(self):
        """Reinitialize browser, context, and page using existing playwright instance."""
        try:
            if not self.playwright:
                self.logger.error("Cannot reopen browser: Playwright instance not available")
                return False
            
            browser_args = {
                'headless': False, 
                'args': [
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-background-timer-throttling',
                    '--disable-backgrounding-occluded-windows',
                    '--disable-renderer-backgrounding',
                ]
            }
            
            if self.proxy_config and self.proxy_config.get('enable_proxy_rotation'):
                proxy_list = self.proxy_config.get('proxies', [])
                if proxy_list:
                    proxy_str = proxy_list[0]
                    parts = proxy_str.split(':')
                    if len(parts) == 4:
                        host, port, username, password = parts
                        browser_args['proxy'] = {
                            'server': f'http://{host}:{port}',
                            'username': username,
                            'password': password
                        }
            
            self.browser = await self.playwright.chromium.launch(**browser_args)
            
            self.context = await self.browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                locale='en-US',
                timezone_id='America/New_York'
            )
            
            # Load saved cookies
            cookies_loaded = False
            if Path(self.cookies_file).exists():
                try:
                    cookies_data = json.loads(Path(self.cookies_file).read_text())
                    if cookies_data:  
                        await self.context.add_cookies(cookies_data)
                        self.logger.info("Loaded saved cookies - will skip login")
                        self.is_logged_in = True 
                        cookies_loaded = True
                except Exception as e:
                    self.logger.warning(f"Failed to load cookies: {e}")
            
            if not cookies_loaded:
                self.logger.info("No saved cookies found - will need to login")
                self.is_logged_in = False
            
            self.page = await self.context.new_page()
            self.page.on("response", self._intercept_response)
            
            self.logger.info("Browser reopened successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to reopen browser: {e}")
            return False
    
    async def cleanup(self):
        """Full cleanup - closes everything including playwright instance."""
        try:
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
            self.logger.info("Playwright resources cleaned up")
        except Exception as e:
            self.logger.error(f"Error during cleanup: {e}")