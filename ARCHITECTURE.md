# Architecture Design Document

## System Overview

The Twitter/X Timeline Scraper is a distributed system consisting of a Chrome extension frontend and a Python backend service. The architecture prioritizes privacy, reliability, and maintainability.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                        User Browser                          │
│  ┌────────────────────────────────────────────────────────┐ │
│  │           Chrome Extension (Frontend)                   │ │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │ │
│  │  │   Popup UI   │  │   Service    │  │  API Helper  │ │ │
│  │  │  (HTML/CSS)  │←→│   Worker     │←→│   (api.js)   │ │ │
│  │  └──────────────┘  └──────────────┘  └──────────────┘ │ │
│  │         ↓                  ↓                  ↓         │ │
│  │         └──────────────────┴──────────────────┘         │ │
│  │                            │                             │ │
│  └────────────────────────────┼─────────────────────────────┘ │
│                               │ HTTP/REST                     │
└───────────────────────────────┼───────────────────────────────┘
                                │
                                ↓
┌─────────────────────────────────────────────────────────────┐
│                    Local Machine (Backend)                   │
│  ┌────────────────────────────────────────────────────────┐ │
│  │              Flask API Server (api_server.py)          │ │
│  │   ┌──────────┬──────────┬──────────┬──────────────┐   │ │
│  │   │  /start  │ /status  │ /export  │   /clear     │   │ │
│  │   └────┬─────┴─────┬────┴─────┬────┴──────┬───────┘   │ │
│  │        │           │          │           │            │ │
│  │        ↓           ↓          ↓           ↓            │ │
│  │   ┌─────────────────────────────────────────────────┐ │ │
│  │   │       ExtensionScraper (Simplified Wrapper)     │ │ │
│  │   └─────────────────────────────────────────────────┘ │ │
│  │                            ↓                           │ │
│  │   ┌─────────────────────────────────────────────────┐ │ │
│  │   │         PlaywrightScraper (Core Logic)          │ │ │
│  │   │   ┌──────────┬──────────────┬────────────────┐  │ │ │
│  │   │   │ Browser  │   GraphQL    │  Timeline      │  │ │ │
│  │   │   │ Control  │ Interceptor  │  Scroller      │  │ │ │
│  │   │   └──────────┴──────────────┴────────────────┘  │ │ │
│  │   └─────────────────────────────────────────────────┘ │ │
│  └────────────────────────────────────────────────────────┘ │
└───────────────────────────────┬─────────────────────────────┘
                                │ Playwright Automation
                                ↓
┌─────────────────────────────────────────────────────────────┐
│                         Twitter/X                            │
│                    https://twitter.com/home                  │
│   ┌────────────────────────────────────────────────────┐   │
│   │          Home Timeline (GraphQL API)               │   │
│   └────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. Chrome Extension (Frontend)

#### Popup UI (`popup.html`, `popup.css`, `popup.js`)
- **Purpose**: User interface for scraping control
- **Responsibilities**:
  - Display settings and controls
  - Show real-time progress
  - Handle user interactions
  - Trigger data export
- **Technology**: HTML5, CSS3, Vanilla JavaScript

#### Service Worker (`service-worker.js`)
- **Purpose**: Background task coordinator
- **Responsibilities**:
  - Handle extension lifecycle events
  - Manage extension state
  - Coordinate with popup
- **Technology**: Manifest V3 Service Worker

#### API Helper (`api.js`)
- **Purpose**: Communication layer with backend
- **Responsibilities**:
  - Make HTTP requests to Flask API
  - Handle errors and timeouts
  - Format request/response data
- **Technology**: Fetch API

### 2. Python Backend (Local Service)

#### Flask API Server (`api_server.py`)
- **Purpose**: REST API endpoint provider
- **Responsibilities**:
  - Expose scraping controls via HTTP
  - Manage scraping state
  - Handle concurrent requests
  - Format and return data
- **Endpoints**:
  - `POST /api/scrape/start` - Initiate scraping
  - `GET /api/scrape/status` - Get progress
  - `POST /api/scrape/stop` - Halt scraping
  - `GET /api/data/export` - Retrieve results
  - `DELETE /api/data/clear` - Reset data
- **Technology**: Flask 3.0, Flask-CORS

#### ExtensionScraper (`extension_scraper.py`)
- **Purpose**: Simplified scraper wrapper
- **Responsibilities**:
  - Initialize scraping components
  - Manage Twitter session
  - Handle login flow
  - Coordinate scraping operations
  - **No AI analysis** (removed for simplicity)
  - **No proxy support** (removed as requested)
- **Technology**: Python 3.11+, asyncio

#### PlaywrightScraper (`playwright_scraper.py`)
- **Purpose**: Core scraping engine
- **Key Method**: `scrape_home_timeline(max_tweets)`
- **Responsibilities**:
  - Browser automation
  - Navigate to home timeline
  - Intercept GraphQL responses
  - Parse tweet data
  - Handle infinite scroll
  - Implement anti-bot measures
- **Technology**: Playwright 1.40+

#### Supporting Modules

**ConfigManager** (`config_manager.py`)
- Simplified configuration validation
- No AI/proxy validation (removed)

**TwitterSession** (`twitter_session.py`)
- Session state management
- Cookie persistence
- Login status tracking

**ProgressManager** (`progress_manager.py`)
- Real-time progress tracking
- Status updates

**CheckpointManager** (`checkpoint_manager.py`)
- Session checkpointing (not used in extension mode)

## Data Flow

### Scraping Flow

```
1. User clicks "Start Scraping"
   ↓
2. popup.js sends POST /api/scrape/start
   ↓
3. api_server.py creates background thread
   ↓
4. ExtensionScraper.scrape_home_timeline()
   ↓
5. PlaywrightScraper.scrape_home_timeline()
   ↓
6. Navigate to https://twitter.com/home
   ↓
7. Intercept GraphQL responses (_intercept_response)
   ↓
8. Parse tweets (_parse_tweets_from_timeline)
   ↓
9. Infinite scroll (_scroll_timeline)
   ↓
10. Apply filters (exclude retweets/replies)
   ↓
11. Format data (author, reactions, URLs)
   ↓
12. Store in scraper_state['scraped_data']
   ↓
13. User clicks "Export JSON"
   ↓
14. popup.js sends GET /api/data/export
   ↓
15. Download JSON file
```

### Status Update Flow

```
1. popup.js polls GET /api/scrape/status every 1-5s
   ↓
2. api_server.py returns current state:
   - status: idle/running/completed/error
   - progress: { tweets_scraped, max_tweets, percentage }
   - error_message (if any)
   ↓
3. popup.js updates UI:
   - Progress bar
   - Tweet count
   - Status text
   - Button states
```

## Design Decisions

### 1. Why Chrome Extension + Local Backend?

**Chosen Architecture**: Split frontend/backend

**Rationale**:
- **Browser Context**: Extension provides authenticated browser environment
- **Python Ecosystem**: Playwright, async libraries optimal in Python
- **Separation of Concerns**: UI logic separate from scraping logic
- **Privacy**: Local execution, no cloud services
- **Flexibility**: Can swap backend without changing extension

**Alternatives Considered**:
- Pure browser extension: Limited scraping capabilities
- Cloud-based: Privacy concerns, costs
- Standalone Python app: No browser UI, less user-friendly

### 2. Why GraphQL Interception?

**Chosen Approach**: Intercept Twitter's GraphQL API responses

**Rationale**:
- **Reliability**: Uses Twitter's own data format
- **Completeness**: All fields available in JSON
- **Efficiency**: No HTML parsing overhead
- **Maintainability**: Less likely to break than DOM scraping
- **Structured Data**: Clean JSON, ready to use

**Implementation**:
```python
async def _intercept_response(self, response: Response):
    if 'UserTweets' in url or 'SearchTimeline' in url:
        data = await response.json()
        self._parse_tweets_from_timeline(data)
```

### 3. Why Flask Over FastAPI?

**Chosen**: Flask 3.0

**Rationale**:
- **Simplicity**: Fewer abstractions, easier to understand
- **Sync/Async Mix**: Can run asyncio tasks in threads
- **Lightweight**: Minimal dependencies
- **Familiarity**: More widely known

**Trade-off**: FastAPI has better async support, but Flask is sufficient for this use case.

### 4. No Proxy Support

**Decision**: Removed proxy functionality

**Rationale**:
- **Simplicity**: Reduces complexity for trial project
- **Local Use**: Extension used on user's own machine
- **User Request**: Explicitly asked to disable proxies
- **Already Logged In**: Using user's authenticated session

### 5. No AI Analysis

**Decision**: Removed AI integration

**Rationale**:
- **Scope**: Not core to scraping functionality
- **User Request**: Explicitly asked to disable AI
- **Can Be Added Later**: Easy to re-enable if needed
- **Simpler Setup**: No OpenAI API key required

### 6. Manifest V3 (Not V2)

**Chosen**: Manifest V3

**Rationale**:
- **Future-proof**: V2 being phased out (2024-2025)
- **Service Workers**: Better performance than background pages
- **Modern APIs**: Improved security and permissions

### 7. Threading Model

**Chosen**: Flask + threading + asyncio

**Implementation**:
```python
def run_scraping_task(...):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    result = loop.run_until_complete(scraper.scrape_home_timeline(...))
    loop.close()

thread = threading.Thread(target=run_scraping_task, daemon=True)
thread.start()
```

**Rationale**:
- **Non-blocking**: Flask server remains responsive
- **Async Scraping**: Playwright requires asyncio
- **Progress Updates**: Can query status while scraping

## Anti-Bot Measures

### Human-like Behavior

1. **Random Scroll Delays**:
   ```python
   delay = random.uniform(scroll_delay_min, scroll_delay_max)
   await asyncio.sleep(delay)
   ```

2. **Variable Scroll Distance**:
   ```python
   await page.evaluate('window.scrollBy(0, window.innerHeight * 0.8)')
   ```

3. **Periodic Deep Refresh**:
   ```python
   if scroll_attempts % 100 == 0:
       await page.evaluate('window.scrollTo(0, 0)')
       await asyncio.sleep(2)
       await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
   ```

### Rate Limiting

- Max tweets per session (configurable)
- Max scroll attempts (prevents infinite loops)
- Backoff on no new tweets
- Respectful delays between actions

### Session Management

- Cookie persistence for re-authentication
- No automated login (user must be logged in)
- Graceful error handling

## Security Considerations

### Data Privacy

- **Local Storage Only**: No cloud uploads
- **User Control**: Clear data button
- **No Credential Storage in Extension**: Only in backend config
- **CORS**: Restricted to localhost

### Authentication

- **No Password in Extension**: Stored only in backend config.ini
- **Cookie-based Auth**: Uses browser's saved session
- **Manual Login**: User authenticates normally

## Performance Optimizations

1. **Async I/O**: Playwright + asyncio for non-blocking operations
2. **Efficient Parsing**: JMESPath for JSON queries
3. **Minimal UI Updates**: Only when status changes
4. **Background Threading**: Scraping doesn't block API server

## Error Handling

### Backend

- Try/except blocks around all async operations
- Logging at INFO level for user actions
- Error messages returned in API responses
- Graceful cleanup on errors

### Extension

- Server connectivity checks
- Status polling with exponential backoff
- User-friendly error messages
- Disabled buttons during operations

## Extensibility

### Adding New Features

1. **New Filters**: Add to popup UI → pass to API → apply in formatting
2. **New Export Formats**: Add endpoint in Flask → update popup.js
3. **Schedule Scraping**: Add cron-like scheduler in service worker
4. **Multiple Accounts**: Add account switcher in extension

### Modifying Scraper

- All scraping logic in `playwright_scraper.py`
- GraphQL parsing in `_parse_tweets_from_timeline()`
- Add new methods to `PlaywrightScraper` class
- Update `ExtensionScraper` to expose new methods

## Testing Strategy

### Manual Testing Checklist

- [ ] Extension loads without errors
- [ ] Server status indicator works
- [ ] Can start scraping
- [ ] Progress updates in real-time
- [ ] Can stop scraping
- [ ] Export downloads JSON
- [ ] Clear data resets state
- [ ] Error handling (server offline)
- [ ] Filter options work (exclude retweets/replies)
- [ ] Settings persist across sessions

### Integration Testing

1. Start backend server
2. Load extension
3. Start scraping with various settings
4. Verify data completeness
5. Test error scenarios
6. Verify exported JSON structure

## Known Technical Debt

1. **No Unit Tests**: Manual testing only (trial project)
2. **No Graceful Stop**: Hard stop via thread (complex to implement)
3. **No Resume**: Cannot pause and resume scraping
4. **Single Account**: One Twitter account per backend instance
5. **Polling-based Status**: Could use WebSockets for real-time updates
6. **No Progress Persistence**: Progress lost if extension closed

## Future Improvements

1. **WebSocket Support**: Real-time status updates instead of polling
2. **Multiple Accounts**: Switch between Twitter accounts
3. **Scheduled Scraping**: Cron-like scheduling
4. **Data Visualization**: Charts and analytics in extension
5. **Resume Functionality**: Save progress and resume later
6. **Cloud Sync**: Optional backup to user's cloud storage
7. **Browser Notifications**: Alert when scraping completes
8. **Error Recovery**: Automatic retry on failures

---

**Document Version**: 1.0  
**Last Updated**: 2025-11-07  
**Author**: Extension Development Team

