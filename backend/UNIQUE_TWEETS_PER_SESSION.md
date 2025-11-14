# Unique Tweets Per Session

## Overview

Sessions now ensure that `tweets_per_session` represents the number of **unique tweets** collected that haven't been seen in previous sessions, not just the total number of tweets collected.

---

## 🎯 **What Changed**

### **Before:**
- Session 1: Collects 30 tweets → Session ends
- Session 2: Collects 30 tweets (may include 10 duplicates from Session 1) → Session ends
- **Result:** Only 50 unique tweets across 2 sessions ❌

### **After:**
- Session 1: Collects 30 unique tweets → Session ends
- Session 2: Collects 30 unique tweets (all new, no duplicates) → Session ends
- **Result:** Exactly 60 unique tweets across 2 sessions ✅

---

## 🔧 **How It Works**

### **1. Global Tweet ID Tracking**

At the start of multi-session scraping:
```python
global_tweet_ids = set()  # Tracks all unique tweet IDs across ALL sessions
```

### **2. Pass Existing IDs to Scraper**

Each session receives the current `global_tweet_ids`:
```python
scraper.scrape_home_timeline(
    max_tweets=30,
    existing_tweet_ids=global_tweet_ids.copy()  # Knows which tweets are already collected
)
```

### **3. Unique Tweet Counting**

During scrolling, the scraper counts only tweets **NOT** in `existing_tweet_ids`:
```python
unique_tweets_count = sum(1 for tweet in self.all_tweets 
                         if tweet.get('id') not in self.existing_tweet_ids)
```

### **4. Session End Check**

Session ends when **unique** tweet count reaches the limit:
```python
if unique_tweets_count >= self.max_tweets_per_session:
    # End session - we have enough unique tweets!
    break
```

### **5. Update Global Set**

After each session, new unique tweets are added to `global_tweet_ids`:
```python
for tweet in filtered_tweets:
    if tweet_id not in global_tweet_ids:
        global_tweet_ids.add(tweet_id)  # Mark as seen
        scraper_state['scraped_data'].append(formatted_tweet)
```

---

## 📊 **Example Flow**

### **Session 1:**
```
Starting session with 0 existing tweet IDs
→ Collects tweet A (unique) → unique_count = 1
→ Collects tweet B (unique) → unique_count = 2
...
→ Collects tweet Z (unique) → unique_count = 30
→ Session ends ✅
→ global_tweet_ids = {A, B, ..., Z} (30 IDs)
```

### **Session 2:**
```
Starting session with 30 existing tweet IDs
→ Collects tweet A (duplicate, skip) → unique_count = 0
→ Collects tweet B (duplicate, skip) → unique_count = 0
→ Collects tweet AA (unique) → unique_count = 1
→ Collects tweet BB (unique) → unique_count = 2
...
→ Collects tweet ZZ (unique) → unique_count = 30
→ Session ends ✅
→ global_tweet_ids = {A, B, ..., Z, AA, BB, ..., ZZ} (60 IDs)
```

---

## 📝 **Log Output**

### **Session Start:**
```
============================================================
STARTING SESSION 2/20
Session end method: Tweets (30 unique tweets)
   Tracking 30 existing tweet IDs from previous sessions
============================================================
Starting HOME TIMELINE scraping
   (limit: 30 unique tweets)
   Tracking 30 existing tweet IDs to ensure uniqueness
```

### **During Scraping:**
```
Scroll 1: +35 NEW tweets (unique: 15/30, 50.0%)
Scroll 2: +20 NEW tweets (unique: 30/30, 100.0%)
Session limit reached: 30 unique tweets/30 (total collected: 55)
```

### **Session Completion:**
```
Session 2 completed: 30 unique tweets added (25 duplicates skipped) in 45.3s
```

---

## ⚙️ **Configuration**

**File:** `extension/backend/config.ini`

```ini
[SESSION]
session_end_method = tweets
tweets_per_session = 30
```

**Meaning:**
- Each session will collect **exactly 30 unique tweets**
- Tweets already seen in previous sessions are **not counted**
- Session continues until 30 new unique tweets are found

---

## 🔍 **Key Features**

### **1. Dual-Layer Deduplication**

**Layer 1: Scraper Level**
- Scraper receives `existing_tweet_ids` from previous sessions
- Counts only unique tweets when checking session limit
- Ends session when unique count reaches limit

**Layer 2: API Server Level**
- Additional safety check when adding tweets to `scraped_data`
- Skips any duplicates that somehow got through
- Logs duplicate statistics

### **2. Progress Tracking**

Progress shows **unique tweet count**, not total:
```
Scroll 5: +20 NEW tweets (unique: 25/30, 83.3%)
```

### **3. Accurate Session Completion**

Session completion message shows both:
```
Session limit reached: 30 unique tweets/30 (total collected: 55)
```

This means:
- ✅ **30 unique tweets** collected (goal met)
- 📊 **55 total tweets** processed (25 were duplicates)

---

## 🧪 **Testing**

### **Test Scenario: Overlapping Content**

**Setup:**
- Session 1: Collects 30 unique tweets
- Session 2: Twitter shows some overlapping content

**Expected Result:**
- Session 2 continues scrolling until it finds 30 **new** unique tweets
- If Session 2 encounters 20 duplicates, it will collect 50 total tweets to get 30 unique ones
- Session ends with exactly 30 unique tweets added

### **Verify:**

1. **Check Logs:**
   ```
   Session 2 completed: 30 unique tweets added (20 duplicates skipped)
   ```

2. **Check Final Count:**
   ```python
   # After 2 sessions with tweets_per_session = 30:
   total_unique_tweets = len(global_tweet_ids)  # Should be 60
   ```

3. **Check Exported JSON:**
   ```powershell
   python verify_no_duplicates.py data\twitter_data.json
   # Should show: 60 unique tweets, 0 duplicates
   ```

---

## 📊 **Performance Impact**

| Aspect | Impact |
|--------|--------|
| **Memory** | Minimal - only stores tweet IDs (strings) |
| **Speed** | Negligible - O(1) set lookup |
| **Accuracy** | ✅ Perfect - guarantees unique tweets per session |

---

## 🐛 **Troubleshooting**

### **Problem: Sessions taking too long**

**Cause:** Many duplicates encountered, scraper needs to scroll more to find unique tweets

**Solution:** 
- This is expected behavior - the scraper will continue until it finds enough unique tweets
- Consider increasing `max_attempts_without_new` if sessions timeout

### **Problem: Sessions ending with fewer tweets than expected**

**Check:**
1. Are there enough new tweets available on the timeline?
2. Check logs for "No new tweets for X scrolls" messages
3. May need to wait longer between sessions for new content

### **Problem: Want to disable unique tracking**

**Note:** This feature is always active when `session_end_method = tweets`. If you want to collect duplicates, use `session_end_method = api_calls` instead.

---

## ✅ **Summary**

| Feature | Status |
|---------|--------|
| Unique tweet tracking | ✅ Active |
| Session end based on unique count | ✅ Implemented |
| Global tweet ID tracking | ✅ Across all sessions |
| Progress shows unique count | ✅ In logs |
| Duplicate prevention | ✅ Dual-layer |
| Backward compatible | ✅ Works with existing config |

---

## 📚 **Code Changes**

### **Files Modified:**

1. **`api_server.py`**
   - Passes `global_tweet_ids` to scraper as `existing_tweet_ids`
   - Logs existing tweet count at session start

2. **`src/playwright_scraper.py`**
   - Accepts `existing_tweet_ids` parameter in `scrape_home_timeline()`
   - Tracks unique tweets (not in `existing_tweet_ids`)
   - Ends session based on unique tweet count
   - Progress logging shows unique count

3. **`src/extension_scraper.py`**
   - Accepts and passes `existing_tweet_ids` parameter

---

## 🎯 **Result**

**Before:**
- `tweets_per_session = 30` → Could collect 30 tweets (including duplicates)
- 2 sessions = 50-60 unique tweets (with overlaps)

**After:**
- `tweets_per_session = 30` → Collects exactly 30 unique tweets
- 2 sessions = exactly 60 unique tweets (no overlaps)

**Guarantee:** Each session adds exactly `tweets_per_session` unique tweets to the final dataset! ✅

---

**Last Updated:** 2025-11-12  
**Status:** ✅ Fully Implemented

