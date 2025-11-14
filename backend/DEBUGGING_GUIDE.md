# Debugging Guide for Twitter/X Scraper

## 📋 Log Files Location

### Where to Find Logs

**Configuration**: `extension/backend/config.ini`
```ini
[LOGGING]
level = DEBUG              # Current level
log_to_file = true         # File logging enabled
log_file = ./logs/scraper.log
```

**Log File Path**:
```
extension/backend/logs/scraper.log
```

**Viewing Logs**:
```powershell
# View all logs
Get-Content extension\backend\logs\scraper.log

# Watch logs in real-time (like tail -f)
Get-Content extension\backend\logs\scraper.log -Wait -Tail 50

# Search for specific text
Select-String -Path extension\backend\logs\scraper.log -Pattern "tweet"

# View last 100 lines
Get-Content extension\backend\logs\scraper.log -Tail 100
```

---

## 🔍 Understanding Network Calls

### Twitter API Endpoints Captured

The scraper intercepts these GraphQL endpoints:

#### **Tweet Data Endpoints** ✅
- `HomeTimeline` - Your home feed (For You tab)
- `HomeLatestTimeline` - Following tab tweets
- `ForYou` - For You recommendations
- `Following` - Following timeline
- `UserTweets` - User profile tweets
- `SearchTimeline` - Search results
- `SearchAdaptive` - Adaptive search
- `TweetDetail` - Individual tweet details

#### **User Data Endpoints** ✅
- `UserByScreenName` - User profile info

### What You'll See in Logs

**Successful Tweet Capture**:
```
🔍 API Call: HomeTimeline
Parsing Home Timeline response
Found 20 entries in timeline
Extracted 15 tweets from this batch
Scroll 1: +15 NEW tweets (total: 15/1000, 1.5%)
```

**API Call Detection**:
```
🔍 API Call: HomeTimeline
🔍 API Call: UserByScreenName
🔍 API Call: Following
```

---

## ❓ What is `user_flow.json`?

### Overview

`user_flow.json` is a **Twitter internal tracking endpoint** that appears in XHR/Fetch calls.

### Purpose

- **Session Management**: Tracks user authentication state
- **Flow Tracking**: Monitors user navigation and interactions
- **Analytics**: Internal metrics for Twitter's analytics
- **Anti-Bot Detection**: May be part of Twitter's bot detection system

### Should You Worry About It?

**No!** This is normal behavior and doesn't affect scraping.

### What It Contains

```json
{
  "flow_token": "...",
  "flow_state": "...",
  "user_id": "...",
  "session_data": { ... }
}
```

**Does NOT contain tweet data!**

### Why It Appears

- Triggered by page navigation
- Part of Twitter's frontend architecture
- Happens on every major interaction
- Completely separate from tweet data APIs

### Scraper Behavior

The scraper **ignores** `user_flow.json` because:
1. It's not in the intercepted endpoint list
2. It doesn't contain tweet data
3. It's just session metadata

---

## 🐛 Common Issues & Solutions

### Issue 1: No Tweets Scraped

**Symptoms**:
```
Scrolled 20 times with 0 tweets extracted
No tweets extracted from 20 entries
```

**Check**:
1. Are API calls being detected?
   ```
   grep "🔍 API Call:" logs/scraper.log
   ```

2. What endpoints are being called?
   - Should see `HomeTimeline`, `Following`, or `ForYou`
   - If seeing other endpoints, Twitter's API might have changed

3. Is parsing happening?
   ```
   grep "Parsing Home Timeline" logs/scraper.log
   ```

**Solution**: Check if Twitter changed their API structure

---

### Issue 2: Login Keeps Failing

**Symptoms**:
```
Failed to enter username: Timeout exceeded
Login verification failed
```

**Solutions**:
1. Try manual login (automatic fallback)
2. Increase timeouts in config.ini
3. Check cookies file exists: `playwright_cookies.json`

---

### Issue 3: Log File Not Created

**Check**:
```powershell
Test-Path extension\backend\logs
Test-Path extension\backend\logs\scraper.log
```

**Solutions**:
1. Ensure `log_to_file = true` in config.ini
2. Check logs directory exists
3. Verify write permissions
4. Look for startup message: `✓ File logging enabled:`

---

## 📊 Log Levels Explained

### DEBUG (Most Verbose)
Shows everything:
- All API calls (including user_flow.json)
- Entry IDs being processed
- Skipped entries
- Data structure parsing attempts
- Function calls with line numbers

### INFO (Recommended for Normal Use)
Shows important events:
- API calls detected (🔍)
- Tweets extracted
- Scroll progress
- Login status

### WARNING
Shows potential issues:
- No tweets found
- Parsing failures
- Cookie verification issues

### ERROR
Shows critical failures:
- Login errors
- Network failures
- Scraping stopped

---

## 🔬 Deep Debugging

### Enable Maximum Logging

**config.ini**:
```ini
[LOGGING]
level = DEBUG
log_to_file = true
```

### Check What's Being Intercepted

Search logs for API calls:
```powershell
Select-String -Path extension\backend\logs\scraper.log -Pattern "🔍 API Call:"
```

### Verify Tweet Extraction

Search for extracted tweets:
```powershell
Select-String -Path extension\backend\logs\scraper.log -Pattern "Extracted .* tweets"
```

### See All Endpoints Called

```powershell
Select-String -Path extension\backend\logs\scraper.log -Pattern "🔍 API Call:" | 
    ForEach-Object { $_.Line -replace '.*🔍 API Call: ', '' } | 
    Sort-Object -Unique
```

This shows all unique endpoints Twitter called during scraping.

---

## 🎯 Expected vs Unexpected Calls

### ✅ Expected for Home Timeline Scraping
- `HomeTimeline` or `HomeLatestTimeline`
- `Following`
- `ForYou`
- `UserByScreenName` (occasionally)
- `user_flow.json` (ignore this)

### ❌ Unexpected (May indicate issues)
- Only seeing `UserTweets` → You're on a profile, not home
- Only seeing `SearchTimeline` → You're on search, not home
- No GraphQL calls at all → Network interception not working

---

## 💡 Tips

1. **Always check logs first** before asking "why isn't it working"
2. **Use DEBUG level** when troubleshooting
3. **Search for error keywords**: `ERROR`, `WARNING`, `failed`, `timeout`
4. **Ignore user_flow.json** - it's normal and harmless
5. **Look for emoji indicators**: 🔍 (API call), ✓ (success), ✗ (failure)

---

## 📞 Getting Help

When reporting issues, include:

1. **Last 50 lines of log**:
   ```powershell
   Get-Content extension\backend\logs\scraper.log -Tail 50
   ```

2. **All API calls detected**:
   ```powershell
   Select-String -Path extension\backend\logs\scraper.log -Pattern "🔍 API Call:"
   ```

3. **Any error messages**:
   ```powershell
   Select-String -Path extension\backend\logs\scraper.log -Pattern "ERROR"
   ```

4. **Your config.ini** (hide sensitive info like passwords!)

---

**Last Updated**: After implementing file logging fix

