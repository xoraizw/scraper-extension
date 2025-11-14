# Session End Method Configuration

## Overview

You can now choose how each session ends: either by **tweet count** or by **HomeTimeline API call count**.

---

## ⚙️ **Configuration**

### **New Config Option**

**File:** `extension/backend/config.ini`

```ini
[SESSION]
# Session end method: "tweets" (end after tweets_per_session) or "api_calls" (end after home_timeline_calls_per_session)
session_end_method = api_calls
tweets_per_session = 70
home_timeline_calls_per_session = 2
```

### **Options:**

1. **`session_end_method = tweets`** (Default)
   - Sessions end after collecting `tweets_per_session` tweets
   - `home_timeline_calls_per_session` is ignored

2. **`session_end_method = api_calls`**
   - Sessions end after intercepting `home_timeline_calls_per_session` HomeTimeline API calls
   - `tweets_per_session` is ignored (no tweet limit)

---

## 📊 **How It Works**

### **Method 1: Tweet Count (`session_end_method = tweets`)**

```ini
[SESSION]
session_end_method = tweets
tweets_per_session = 70
```

**Behavior:**
- Session ends when **70 tweets** are collected
- `home_timeline_calls_per_session` is ignored
- Works the same as before (backward compatible)

**Example:**
```
Session 1:
  → Collects 35 tweets
  → Collects 35 more tweets (total: 70)
  → Session ends ✅
```

### **Method 2: API Call Count (`session_end_method = api_calls`)**

```ini
[SESSION]
session_end_method = api_calls
home_timeline_calls_per_session = 2
```

**Behavior:**
- Session ends after **2 HomeTimeline API calls** are intercepted
- No tweet count limit (collects as many tweets as possible)
- More precise control over session duration

**Example:**
```
Session 1:
  → Scroll → HomeTimeline call #1 intercepted
  → Scroll → HomeTimeline call #2 intercepted
  → Session ends ✅ (regardless of tweet count)
```

---

## 🔄 **Priority Order**

When `session_end_method = api_calls`:
1. **HomeTimeline call limit** (highest priority)
2. No new tweets for X scrolls
3. Reached bottom of timeline

When `session_end_method = tweets`:
1. **Tweet count limit** (highest priority)
2. No new tweets for X scrolls
3. Reached bottom of timeline

---

## 📝 **Log Output Examples**

### **Method: API Calls**
```
Starting session-based scraping: 2 HomeTimeline calls/session, target: 1000 tweets
============================================================
STARTING SESSION 1/20
Session end method: API calls (2 calls)
============================================================
Starting HOME TIMELINE scraping
   Session will end after 2 HomeTimeline API calls
Parsing Home Timeline response (call #1)
Parsing Home Timeline response (call #2)
HomeTimeline call limit reached: 2/2
   Ending session with 68 tweets collected
Session 1 completed: 68 unique tweets added (0 duplicates skipped) in 45.3s
```

### **Method: Tweets**
```
Starting session-based scraping: 70 tweets/session, target: 1000 tweets
============================================================
STARTING SESSION 1/20
Session end method: Tweets (70 tweets)
============================================================
Starting HOME TIMELINE scraping
   (limit: 70 tweets)
Scroll 1: +35 NEW tweets (total: 35/70, 50.0%)
Scroll 2: +35 NEW tweets (total: 70/70, 100.0%)
Session limit reached: 70/70 tweets
Session 1 completed: 70 unique tweets added (0 duplicates skipped) in 42.1s
```

---

## 🎛️ **Configuration Examples**

### **Example 1: API Call Method (Recommended for Rate Limits)**
```ini
[SESSION]
session_end_method = api_calls
home_timeline_calls_per_session = 2
tweets_per_session = 70  # Ignored when using api_calls
```
**Use case:** Want precise control over API call frequency to avoid rate limits

### **Example 2: Tweet Count Method (Traditional)**
```ini
[SESSION]
session_end_method = tweets
tweets_per_session = 70
home_timeline_calls_per_session = 2  # Ignored when using tweets
```
**Use case:** Want consistent tweet collection per session

### **Example 3: Aggressive API Call Method**
```ini
[SESSION]
session_end_method = api_calls
home_timeline_calls_per_session = 5
```
**Use case:** Want longer sessions with more API calls (higher risk of rate limits)

### **Example 4: Conservative API Call Method**
```ini
[SESSION]
session_end_method = api_calls
home_timeline_calls_per_session = 1
```
**Use case:** Very conservative, minimal API calls per session (lowest rate limit risk)

---

## 🔧 **Implementation Details**

### **Files Modified:**

1. **`config.ini`**
   - Added `session_end_method` option

2. **`src/config_manager.py`**
   - Reads `session_end_method` from config
   - Validates value (must be 'tweets' or 'api_calls')
   - Defaults to 'tweets' if invalid

3. **`api_server.py`**
   - Checks `session_end_method` setting
   - Sets parameters accordingly:
     - If `api_calls`: `max_tweets = None`, `home_timeline_calls_per_session = value`
     - If `tweets`: `max_tweets = tweets_per_session`, `home_timeline_calls_per_session = None`
   - Works in both multi-session and single-session modes

4. **`src/extension_scraper.py`**
   - Updated `scrape_home_timeline()` to accept `home_timeline_calls_per_session` parameter
   - Passes parameter to `playwright_scraper.scrape_home_timeline()`

---

## 🧪 **Testing**

### **Test 1: API Call Method**

1. **Set config:**
```ini
[SESSION]
session_end_method = api_calls
home_timeline_calls_per_session = 2
```

2. **Start scraping**

3. **Verify:**
   - Logs show "Session end method: API calls (2 calls)"
   - Session ends after exactly 2 HomeTimeline calls
   - Tweet count may vary

### **Test 2: Tweet Count Method**

1. **Set config:**
```ini
[SESSION]
session_end_method = tweets
tweets_per_session = 70
```

2. **Start scraping**

3. **Verify:**
   - Logs show "Session end method: Tweets (70 tweets)"
   - Session ends after exactly 70 tweets
   - API call count may vary

---

## 🐛 **Troubleshooting**

### **Problem: Sessions not ending**

**Check:**
1. Is `session_end_method` set correctly? (must be 'tweets' or 'api_calls')
2. Are the corresponding values set? (`tweets_per_session` or `home_timeline_calls_per_session`)
3. Check logs for "Session end method: ..." message

### **Problem: Wrong method being used**

**Solution:** Check config file for typos:
- `session_end_method = api_calls` (not `api_call` or `apicalls`)
- `session_end_method = tweets` (not `tweet` or `tweet_count`)

### **Problem: Both limits being applied**

**Solution:** This shouldn't happen. The code explicitly sets one to `None` based on the method. If you see this, check:
1. Config file syntax
2. Restart backend server after config changes

---

## ✅ **Summary**

| Feature | Status |
|---------|--------|
| Config option added | ✅ `session_end_method` |
| Tweet count method | ✅ Works (default) |
| API call count method | ✅ Works |
| Backward compatible | ✅ Defaults to 'tweets' |
| Single-session mode | ✅ Respects setting |
| Multi-session mode | ✅ Respects setting |
| Logging | ✅ Shows selected method |

---

## 📚 **Quick Reference**

### **To use API call method:**
```ini
[SESSION]
session_end_method = api_calls
home_timeline_calls_per_session = 2
```

### **To use tweet count method:**
```ini
[SESSION]
session_end_method = tweets
tweets_per_session = 70
```

### **Default (if not specified):**
- `session_end_method = tweets` (backward compatible)

---

**Last Updated:** 2025-11-12  
**Status:** ✅ Fully Implemented

