# Browser Restart Between Sessions

## Overview

The scraper now **closes the Chromium browser after each session** and **reopens it before the next session**, while ensuring all scraped data is accumulated in the same JSON file.

---

## 🎯 **What Changed**

### **Before:**
- Browser stayed open across all sessions
- Single browser instance for entire scraping run
- Potential memory/resource accumulation

### **After:**
- Browser closes after each session completes
- Browser reopens before each new session starts
- Cookies are saved and reloaded automatically
- All data still accumulates in same JSON file ✅

---

## 🔧 **How It Works**

### **1. After Session Completes**

```python
# Session completes
→ Save cookies to file
→ Close browser window
→ Close browser context
→ Close browser instance
→ Keep Playwright instance (for reuse)
```

### **2. Wait Period**

```python
# Wait for next session (if configured)
→ Browser remains closed during wait
→ Saves system resources
```

### **3. Before Next Session**

```python
# Reopen browser
→ Launch new browser instance (reusing Playwright)
→ Create new context
→ Load saved cookies
→ Create new page
→ Set up response interceptor
→ Verify login status
```

---

## 📊 **Flow Diagram**

```
Session 1:
  → Browser opens (initial)
  → Login (if needed)
  → Scrape tweets
  → Save cookies
  → Close browser ✅

Wait Period:
  → Browser closed
  → System resources freed

Session 2:
  → Reopen browser
  → Load cookies (auto-login)
  → Scrape tweets
  → Save cookies
  → Close browser ✅

Wait Period:
  → Browser closed

Session 3:
  → Reopen browser
  → Load cookies (auto-login)
  → Scrape tweets
  → Save cookies
  → Close browser ✅

Final Cleanup:
  → Close browser
  → Stop Playwright
```

---

## 🔐 **Cookie Management**

### **Automatic Cookie Saving**

Before closing browser:
```python
cookies = await context.cookies()
save_to_file(cookies)  # playwright_cookies.json
```

### **Automatic Cookie Loading**

When reopening browser:
```python
cookies = load_from_file()  # playwright_cookies.json
await context.add_cookies(cookies)
is_logged_in = True  # Skip login if cookies valid
```

### **Login Fallback**

If cookies are invalid/expired:
```python
if not is_logged_in:
    attempt_login()  # Manual or automated
```

---

## 📝 **Log Output**

### **After Session:**
```
Session 1 completed: 30 unique tweets added (0 duplicates skipped) in 45.3s
Closing browser after session completion...
Saved cookies before closing browser
Browser closed (Playwright instance kept for reuse)
```

### **Before Next Session:**
```
Reopening browser for new session...
Browser reopened successfully
Loaded saved cookies - will skip login
============================================================
STARTING SESSION 2/20
============================================================
```

### **If Login Needed:**
```
Reopening browser for new session...
Browser reopened successfully
No saved cookies found - will need to login
Not logged in after reopening - attempting login...
Successfully logged in with Playwright
```

---

## 🎛️ **Configuration**

**No configuration changes needed!** Browser restart is **automatic** and **always active** for multi-session scraping.

**File:** `extension/backend/config.ini`

```ini
[SESSION]
session_delay_min = 2
session_delay_max = 4
```

**Meaning:**
- Browser closes after each session
- Waits 2-4 minutes (browser closed)
- Browser reopens before next session

---

## ✅ **Benefits**

| Benefit | Description |
|---------|-------------|
| **Resource Management** | Browser closed = memory freed between sessions |
| **Fresh State** | Each session starts with clean browser state |
| **Reduced Detection** | Different browser instances may appear more natural |
| **Automatic Login** | Cookies saved/loaded automatically |
| **Data Continuity** | All data still accumulates in same JSON file |

---

## 🔍 **Data Accumulation**

### **How Data is Preserved**

Data accumulation happens at the **API server level**, not browser level:

```python
# In api_server.py
global_tweet_ids = set()  # Persists across browser restarts
scraper_state['scraped_data'] = []  # Accumulates all sessions

# After each session:
for tweet in filtered_tweets:
    if tweet_id not in global_tweet_ids:
        scraper_state['scraped_data'].append(tweet)  # Added to same list
        global_tweet_ids.add(tweet_id)
```

**Result:** All sessions add to the **same** `scraper_state['scraped_data']` list, which is exported as a single JSON file.

---

## 🧪 **Testing**

### **Test Scenario: Multi-Session Scraping**

1. **Start scraping** with 3+ sessions configured
2. **Watch browser:**
   - Session 1: Browser opens → Scrapes → Browser closes ✅
   - Wait period: Browser stays closed ✅
   - Session 2: Browser reopens → Scrapes → Browser closes ✅
   - Wait period: Browser stays closed ✅
   - Session 3: Browser reopens → Scrapes → Browser closes ✅

3. **Check logs:**
   ```
   Closing browser after session completion...
   Reopening browser for new session...
   Browser reopened successfully
   ```

4. **Verify data:**
   - Export JSON after all sessions
   - Should contain tweets from ALL sessions
   - No duplicates across sessions

---

## 🐛 **Troubleshooting**

### **Problem: Browser fails to reopen**

**Check:**
1. Are cookies saved? Check `playwright_cookies.json` exists
2. Check logs for "Failed to reopen browser" error
3. Verify Playwright instance is still available

**Solution:**
- If cookies missing, first session will need manual login
- If Playwright error, check system resources

### **Problem: Login required after each restart**

**Cause:** Cookies expired or invalid

**Solution:**
- Cookies are automatically saved/loaded
- If login still required, cookies may have expired
- Manual login will save new cookies for next session

### **Problem: Data not accumulating**

**Check:**
1. Verify `scraper_state['scraped_data']` is being used
2. Check that sessions are completing successfully
3. Verify export happens after all sessions

**Solution:**
- Data accumulation is automatic
- Each session adds to the same list
- Export only after all sessions complete

---

## 📚 **Code Changes**

### **Files Modified:**

1. **`src/playwright_scraper.py`**
   - Added `close_browser()` - Closes browser but keeps Playwright
   - Added `reopen_browser()` - Reopens browser with saved cookies
   - Modified `cleanup()` - Full cleanup (closes everything)

2. **`src/extension_scraper.py`**
   - Added `close_browser()` - Wrapper method
   - Added `reopen_browser()` - Wrapper method

3. **`api_server.py`**
   - Closes browser after each session
   - Reopens browser before each new session (except first)
   - Verifies login after reopening
   - Handles errors gracefully

---

## 🔄 **Session Lifecycle**

### **Complete Flow:**

```
1. First Session:
   → Initialize Playwright
   → Launch browser
   → Login (if needed)
   → Scrape
   → Close browser

2. Wait Period:
   → Browser closed
   → System idle

3. Subsequent Sessions:
   → Reopen browser (reuse Playwright)
   → Load cookies
   → Verify login
   → Scrape
   → Close browser
   → Repeat...

4. Final Cleanup:
   → Close browser
   → Stop Playwright
   → Export data
```

---

## ✅ **Summary**

| Feature | Status |
|---------|--------|
| Browser closes after session | ✅ Implemented |
| Browser reopens before next session | ✅ Implemented |
| Cookies saved automatically | ✅ Before closing |
| Cookies loaded automatically | ✅ When reopening |
| Login verification | ✅ After reopening |
| Data accumulation | ✅ Same JSON file |
| Error handling | ✅ Graceful fallback |
| Resource management | ✅ Memory freed between sessions |

---

## 🎯 **Result**

**Before:**
- Browser stays open for entire run
- Memory accumulates
- Single browser instance

**After:**
- Browser closes after each session ✅
- Browser reopens before each session ✅
- Memory freed between sessions ✅
- All data in same JSON file ✅
- Automatic cookie management ✅

---

**Last Updated:** 2025-11-12  
**Status:** ✅ Fully Implemented

