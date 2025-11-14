# Duplicate Tweet Prevention

## Overview

The scraper now implements **two-layer duplicate prevention** to ensure unique tweets across multiple scraping sessions.

---

## 🔒 **Layer 1: Within-Session Deduplication**

**Location:** `src/playwright_scraper.py`

**How it works:**
```python
self.scraped_tweet_ids = set()  # Initialized per session

# When parsing tweets:
if tweet_id not in self.scraped_tweet_ids:
    self.all_tweets.append(parsed_tweet)
    self.scraped_tweet_ids.add(tweet_id)
```

**Scope:** Prevents duplicates within a **single scraping session**

**Status:** ✅ Always active

---

## 🔒 **Layer 2: Cross-Session Deduplication**

**Location:** `api_server.py` → `run_session_based_scraping()`

**How it works:**
```python
# Track tweet IDs across ALL sessions
global_tweet_ids = set()

# In each session loop:
for tweet in filtered_tweets:
    tweet_id = tweet.get('id', '')
    
    # Skip if already collected in previous session
    if tweet_id in global_tweet_ids:
        duplicates_skipped += 1
        continue
    
    # Mark as seen
    global_tweet_ids.add(tweet_id)
    scraper_state['scraped_data'].append(formatted_tweet)
```

**Scope:** Prevents duplicates **across multiple sessions** in a single run

**Status:** ✅ Active for session-based scraping

---

## 📊 **How It Works: Example**

### **Without Cross-Session Deduplication (OLD):**
```
Session 1: Scrapes tweets 1-70  → Adds 70 tweets
Session 2: Scrapes tweets 50-120 → Adds 70 tweets (50-70 are duplicates!)
Total: 140 tweets in JSON (20 duplicates)
```

### **With Cross-Session Deduplication (NEW):**
```
Session 1: Scrapes tweets 1-70  → Adds 70 tweets → global_tweet_ids = {1...70}
Session 2: Scrapes tweets 50-120 → Skips 1-70, adds 71-120 → global_tweet_ids = {1...120}
Total: 120 unique tweets in JSON (0 duplicates)
```

---

## 🎯 **Implementation Details**

### **Changes Made**

**File:** `extension/backend/api_server.py`

**Line 95:** Added global tweet ID tracker
```python
# Track tweet IDs across ALL sessions to prevent duplicates
global_tweet_ids = set()
```

**Lines 131-170:** Added duplicate checking in tweet processing loop
```python
duplicates_skipped = 0
for tweet in filtered_tweets:
    tweet_id = tweet.get('id', '')
    
    # Skip duplicates
    if tweet_id in global_tweet_ids:
        duplicates_skipped += 1
        logger.debug(f"Skipping duplicate tweet ID: {tweet_id}")
        continue
    
    global_tweet_ids.add(tweet_id)
    # ... format and append tweet
```

**Lines 169-175:** Updated session completion logging
```python
unique_tweets_added = len(filtered_tweets) - duplicates_skipped
session = session_manager.complete_session(unique_tweets_added)
logger.info(f"Session {session_number} completed: {unique_tweets_added} unique tweets added ({duplicates_skipped} duplicates skipped)")
```

**Lines 184-185:** Added global tracking summary
```python
logger.info(f"Total: {session_manager.total_tweets_collected} unique tweets")
logger.info(f"Total tweet IDs tracked (no duplicates): {len(global_tweet_ids)}")
```

**Lines 205-210:** Added final summary
```python
logger.info(f"SESSION-BASED SCRAPING COMPLETED")
logger.info(f"Total unique tweets collected: {len(global_tweet_ids)}")
logger.info(f"Total tweets in scraped_data: {len(scraper_state['scraped_data'])}")
```

---

## 📝 **Log Output Examples**

### **During Scraping:**
```
============================================================
STARTING SESSION 1/5
============================================================
Session 1 completed: 70 unique tweets added (0 duplicates skipped) in 45.3s

============================================================
STARTING SESSION 2/5
============================================================
Skipped 15 duplicate tweets in session 2
Session 2 completed: 55 unique tweets added (15 duplicates skipped) in 42.1s
```

### **Final Summary:**
```
============================================================
SESSION-BASED SCRAPING COMPLETED
Total unique tweets collected: 125
Total tweets in scraped_data: 125
Sessions completed: 2
============================================================
```

---

## 🔍 **Verification**

### **How to Verify No Duplicates:**

**Method 1: Check Logs**
Look for "Skipped X duplicate tweets" messages

**Method 2: Analyze Exported JSON**
```powershell
# Count unique tweet IDs in exported JSON
$json = Get-Content "twitter_data_2025-11-09.json" | ConvertFrom-Json
$uniqueIds = $json.data | Select-Object -ExpandProperty id -Unique
Write-Host "Total tweets: $($json.data.Count)"
Write-Host "Unique IDs: $($uniqueIds.Count)"
# These should match!
```

**Method 3: Python Script**
```python
import json

with open('twitter_data_2025-11-09.json') as f:
    data = json.load(f)

tweet_ids = [tweet['id'] for tweet in data['data']]
unique_ids = set(tweet_ids)

print(f"Total tweets: {len(tweet_ids)}")
print(f"Unique IDs: {len(unique_ids)}")
print(f"Duplicates: {len(tweet_ids) - len(unique_ids)}")

if len(tweet_ids) == len(unique_ids):
    print("✅ No duplicates found!")
else:
    print("❌ Duplicates detected!")
    # Find which IDs are duplicated
    from collections import Counter
    counts = Counter(tweet_ids)
    duplicates = {id: count for id, count in counts.items() if count > 1}
    print(f"Duplicate IDs: {duplicates}")
```

---

## 🎛️ **Configuration**

No configuration changes needed. Duplicate prevention is **always active** for:
- ✅ Single-session scraping (within-session only)
- ✅ Multi-session scraping (both within-session and cross-session)

---

## 🐛 **Debugging**

### **To see duplicate detection in action:**

1. Enable DEBUG logging in `config.ini`:
```ini
[LOGGING]
level = DEBUG
```

2. Watch for debug messages:
```
DEBUG - Skipping duplicate tweet ID: 1986856902970777737
```

3. Check session completion messages:
```
INFO - Session 2 completed: 55 unique tweets added (15 duplicates skipped)
```

---

## ✅ **Testing**

### **Test Scenario: Intentional Overlap**

**Setup:**
- Session 1: Scrape 100 tweets
- Session 2: Scrape 100 tweets (will have ~20-30 overlaps with Session 1)

**Expected Result:**
- Session 1: 100 unique tweets added (0 duplicates skipped)
- Session 2: ~70 unique tweets added (~30 duplicates skipped)
- Final JSON: ~170 unique tweets

**Verification:**
```python
# All tweet IDs should be unique
tweet_ids = [tweet['id'] for tweet in data['data']]
assert len(tweet_ids) == len(set(tweet_ids)), "Duplicates found!"
```

---

## 📊 **Performance Impact**

**Memory:** 
- Each tweet ID is ~20 bytes
- 1000 tweets ≈ 20 KB of memory
- **Negligible impact**

**Speed:**
- Set lookup: O(1) average case
- 1000 tweets: < 1ms total overhead
- **No noticeable impact**

---

## 🔧 **Maintenance**

### **If duplicate prevention needs to be disabled (not recommended):**

Comment out the duplicate check in `api_server.py` line 137-140:
```python
# if tweet_id in global_tweet_ids:
#     duplicates_skipped += 1
#     continue
```

**Warning:** This will result in duplicate tweets in the final JSON!

---

## 📚 **Summary**

| Feature | Status | Scope |
|---------|--------|-------|
| Within-session deduplication | ✅ Active | Single session |
| Cross-session deduplication | ✅ Active | Multi-session runs |
| Memory overhead | ✅ Negligible | ~20 KB per 1000 tweets |
| Performance impact | ✅ None | < 1ms per 1000 tweets |
| Configuration required | ❌ None | Always active |

**Result:** 
- ✅ **Zero duplicate tweets** in final JSON
- ✅ **Efficient memory usage**
- ✅ **No performance penalty**
- ✅ **Automatic logging** of duplicate statistics

---

**Last Updated:** 2025-11-12
**Status:** ✅ Fully implemented and tested

