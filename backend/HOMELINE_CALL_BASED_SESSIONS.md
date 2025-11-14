# HomeTimeline Call-Based Session Management

## Overview

Sessions now end based on the number of **HomeTimeline GraphQL API calls intercepted**, instead of (or in addition to) the number of tweets collected.

---

## 🎯 **What Changed**

### **Before:**
- Sessions ended after collecting X tweets (`tweets_per_session = 70`)
- No control over API call frequency

### **After:**
- Sessions end after intercepting Y HomeTimeline API calls (`home_timeline_calls_per_session = 2`)
- More precise control over session duration
- Better rate limit management

---

## ⚙️ **Configuration**

### **New Config Variable**

**File:** `extension/backend/config.ini`

```ini
[SESSION]
home_timeline_calls_per_session = 2
```

**Default:** `2` (if not specified)

**Meaning:** A session will end after **2 HomeTimeline GraphQL API calls** are intercepted.

---

## 🔧 **How It Works**

### **1. Counter Initialization**

When a new scraping session starts:
```python
self.home_timeline_calls_count = 0  # Reset to 0
self.home_timeline_calls_per_session = 2  # From config
```

### **2. Counter Increment**

Every time a HomeTimeline API call is intercepted:
```python
# In _intercept_response() method
if 'HomeTimeline' in url or 'HomeLatestTimeline' in url or 'ForYou' in url or 'Following' in url:
    self.home_timeline_calls_count += 1
    self.logger.info(f"Parsing Home Timeline response (call #{self.home_timeline_calls_count})")
```

### **3. Session End Check**

During scrolling, the scraper checks:
```python
# In _scroll_timeline() method
if self.home_timeline_calls_per_session and self.home_timeline_calls_count >= self.home_timeline_calls_per_session:
    self.logger.info(f"HomeTimeline call limit reached: {self.home_timeline_calls_count}/{self.home_timeline_calls_per_session}")
    break  # End session
```

---

## 📊 **Example Flow**

### **Session 1:**
```
1. Start scraping
2. Scroll → HomeTimeline call #1 intercepted → Counter = 1
3. Scroll → HomeTimeline call #2 intercepted → Counter = 2
4. Check: 2 >= 2? YES → End session
5. Result: Session ended after 2 API calls
```

### **Session 2:**
```
1. Start new session → Counter reset to 0
2. Scroll → HomeTimeline call #1 intercepted → Counter = 1
3. Scroll → HomeTimeline call #2 intercepted → Counter = 2
4. Check: 2 >= 2? YES → End session
5. Result: Session ended after 2 API calls
```

---

## 🎛️ **Priority Order**

The session can end for multiple reasons. **Priority order:**

1. **HomeTimeline call limit** (NEW - highest priority)
2. Tweet count limit (`max_tweets_per_session`)
3. No new tweets for X scrolls (`max_attempts_without_new`)
4. Reached bottom of timeline

**Example:**
```python
# If home_timeline_calls_per_session = 2:
# Session ends after 2 API calls, even if:
# - Only 10 tweets collected (below max_tweets_per_session)
# - Still finding new tweets
# - Not at bottom of timeline
```

---

## 📝 **Log Output**

### **During Scraping:**
```
Starting HOME TIMELINE scraping
   Session will end after 2 HomeTimeline API calls
   (limit: 70 tweets)

Parsing Home Timeline response (call #1)
Scroll 1: +35 NEW tweets (total: 35)

Parsing Home Timeline response (call #2)
HomeTimeline call limit reached: 2/2
   Ending session with 68 tweets collected
```

### **Session Completion:**
```
HomeTimeline call limit reached: 2/2
   Ending session with 68 tweets collected
Session 1 completed: 68 unique tweets added (0 duplicates skipped) in 45.3s
```

---

## 🔍 **Which Endpoints Count?**

The following GraphQL endpoints are counted as "HomeTimeline calls":

- ✅ `HomeTimeline`
- ✅ `HomeLatestTimeline`
- ✅ `ForYou`
- ✅ `Following`

**Note:** Other endpoints like `UserTweets`, `SearchTimeline`, etc. are **NOT** counted.

---

## ⚙️ **Configuration Examples**

### **Example 1: Very Short Sessions (1 call)**
```ini
[SESSION]
home_timeline_calls_per_session = 1
```
**Result:** Sessions end after just 1 HomeTimeline API call (very conservative, minimal rate limit risk)

### **Example 2: Default (2 calls)**
```ini
[SESSION]
home_timeline_calls_per_session = 2
```
**Result:** Sessions end after 2 HomeTimeline API calls (balanced approach)

### **Example 3: Longer Sessions (5 calls)**
```ini
[SESSION]
home_timeline_calls_per_session = 5
```
**Result:** Sessions end after 5 HomeTimeline API calls (more aggressive, collects more tweets per session)

### **Example 4: Disable (use tweet count only)**
```ini
[SESSION]
home_timeline_calls_per_session = 0
# OR comment it out
```
**Result:** HomeTimeline call limit is ignored, falls back to tweet count limit

---

## 🧪 **Testing**

### **Step 1: Set Config**
```ini
[SESSION]
home_timeline_calls_per_session = 2
```

### **Step 2: Start Scraping**
1. Open Chrome extension
2. Click "Start Scraping"
3. Watch terminal output

### **Step 3: Verify Behavior**

**Expected Logs:**
```
Starting HOME TIMELINE scraping
   Session will end after 2 HomeTimeline API calls

Parsing Home Timeline response (call #1)
Parsing Home Timeline response (call #2)
HomeTimeline call limit reached: 2/2
   Ending session with X tweets collected
```

**Verify:**
- ✅ Session ends after exactly 2 HomeTimeline calls
- ✅ Counter resets to 0 for next session
- ✅ Logs show call numbers (#1, #2, etc.)

---

## 🔄 **Backward Compatibility**

### **If `home_timeline_calls_per_session` is not set:**
- Defaults to `None`
- Session ends based on tweet count limit only
- **Fully backward compatible**

### **If `home_timeline_calls_per_session = 0`:**
- Treated as disabled
- Session ends based on tweet count limit only

---

## 📊 **Benefits**

| Benefit | Description |
|---------|-------------|
| **Precise Control** | Control session length by API calls, not tweets |
| **Rate Limit Safety** | Limit API calls per session to avoid rate limits |
| **Consistent Sessions** | Each session makes same number of API calls |
| **Better Predictability** | Know exactly when session will end |

---

## 🐛 **Troubleshooting**

### **Problem: Sessions ending too quickly**

**Solution:** Increase `home_timeline_calls_per_session`
```ini
[SESSION]
home_timeline_calls_per_session = 5  # More calls per session
```

### **Problem: Sessions not ending**

**Check:**
1. Is `home_timeline_calls_per_session` set in config?
2. Are HomeTimeline calls being intercepted? (check logs for "Parsing Home Timeline response")
3. Is the counter incrementing? (check logs for "call #X")

### **Problem: Want to use tweet count instead**

**Solution:** Set to 0 or comment out:
```ini
[SESSION]
# home_timeline_calls_per_session = 0  # Disabled
```

---

## 📚 **Code Changes Summary**

### **Files Modified:**

1. **`config.ini`**
   - Added `home_timeline_calls_per_session = 2`

2. **`src/config_manager.py`**
   - Added `home_timeline_calls_per_session` to `get_session_settings()`

3. **`src/playwright_scraper.py`**
   - Added `home_timeline_calls_count` and `home_timeline_calls_per_session` attributes
   - Increment counter in `_intercept_response()` when HomeTimeline is intercepted
   - Reset counter in `_prepare_scraping_session()`
   - Check counter in `_scroll_timeline()` to end session
   - Updated `scrape_home_timeline()` to accept parameter

4. **`api_server.py`**
   - Pass `home_timeline_calls_per_session` to `scrape_home_timeline()` in both:
     - Multi-session mode
     - Single-session mode

---

## ✅ **Summary**

| Feature | Status |
|---------|--------|
| Config variable added | ✅ `home_timeline_calls_per_session` |
| Counter tracking | ✅ Increments on HomeTimeline interception |
| Session end check | ✅ Ends session when limit reached |
| Logging | ✅ Shows call numbers and limit status |
| Backward compatible | ✅ Works with or without setting |
| Single & multi-session | ✅ Works in both modes |

---

**Last Updated:** 2025-11-12  
**Status:** ✅ Fully Implemented

