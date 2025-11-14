# Logging Status & Verification Guide

## ✅ Current Status

Your server is configured correctly! Here's what's happening:

### **Server Startup** (What you're seeing now)
```
2025-11-08 12:57:49,478 - __main__ - INFO - Starting Twitter/X Scraper API Server...
2025-11-08 12:57:49,478 - __main__ - INFO - Server running on http://localhost:5000
...
* Running on http://127.0.0.1:5000
```

**This is normal!** At this stage:
- ✅ Server is running
- ✅ API endpoints are ready
- ⏳ File logging not initialized yet (will happen when scraping starts)

---

## 📝 When File Logging Activates

File logging initializes when you **start scraping** (not at server startup).

### **What triggers logging initialization?**
1. Clicking "Start Scraping" in Chrome extension
2. Making a POST request to `/api/scrape/start`

### **What you'll see in terminal:**
```
✓ File logging enabled: C:\Users\...\extension\backend\logs\scraper.log
2025-11-08 13:00:00,000 - extension_scraper - INFO - Initialized Twitter session for @YourUsername
2025-11-08 13:00:00,001 - extension_scraper - INFO - Initialized progress manager
```

---

## 🧪 Verification Steps

### **Step 1: Start Your Extension**
1. Open Chrome extension
2. Click **"Start Scraping"**
3. Watch the terminal output

### **Step 2: Check Log File Created**
Run this PowerShell command:
```powershell
.\check_logs.ps1
```

Or manually check:
```powershell
Test-Path logs\scraper.log
```

### **Step 3: View Log Contents**
```powershell
# View all logs
Get-Content logs\scraper.log

# Watch logs in real-time
Get-Content logs\scraper.log -Wait -Tail 50

# Check last 20 lines
Get-Content logs\scraper.log -Tail 20
```

---

## 📊 What You Should See in Logs

### **Successful Logging Example:**

```
2025-11-08 13:00:00,000 - extension_scraper - INFO - _setup_logging:71 - ✓ File logging enabled
2025-11-08 13:00:01,123 - src.playwright_scraper - INFO - initialize:52 - Playwright scraper initialized
2025-11-08 13:00:05,456 - src.playwright_scraper - INFO - login:458 - Already logged in with saved cookies - verifying...
2025-11-08 13:00:08,789 - src.playwright_scraper - INFO - _intercept_response:133 - 🔍 API Call: HomeTimeline
2025-11-08 13:00:08,790 - src.playwright_scraper - INFO - _intercept_response:167 - Parsing Home Timeline response
2025-11-08 13:00:08,791 - src.playwright_scraper - INFO - _parse_tweets_from_timeline:237 - Found 20 entries in timeline
2025-11-08 13:00:08,792 - src.playwright_scraper - INFO - _parse_tweets_from_timeline:262 - Extracted 15 tweets from this batch
2025-11-08 13:00:10,000 - src.playwright_scraper - INFO - _scroll_timeline:1014 - Scroll 1: +15 NEW tweets (total: 15/1000, 1.5%)
```

### **Key Indicators:**
- ✅ `🔍 API Call: HomeTimeline` - Twitter API being intercepted
- ✅ `Parsing Home Timeline response` - Data being processed
- ✅ `Extracted X tweets from this batch` - Tweets being captured
- ✅ `Scroll N: +X NEW tweets` - Scraping progressing

---

## 🔍 Common Log Patterns

### **Good Signs** ✅
```
🔍 API Call: HomeTimeline
Parsing Home Timeline response
Extracted 15 tweets from this batch
Scroll 1: +15 NEW tweets (total: 15/1000, 1.5%)
```

### **Warning Signs** ⚠️
```
No timeline instructions found in any known format
No tweets extracted from 20 entries
user_flow.json  ← This is normal, ignore it
```

### **Error Signs** ❌
```
ERROR - Failed to login before scraping
ERROR - Scrolled 20 times with 0 tweets extracted
ERROR - Timeout exceeded
```

---

## 🛠️ Quick Diagnostic Commands

### **Check if logging is working:**
```powershell
.\check_logs.ps1
```

### **See all API calls:**
```powershell
Select-String -Path logs\scraper.log -Pattern "API Call:" | 
    ForEach-Object { $_.Line -replace '.*API Call: ', '' } | 
    Sort-Object -Unique
```

### **Count tweets extracted:**
```powershell
Select-String -Path logs\scraper.log -Pattern "Extracted.*tweets"
```

### **Find all errors:**
```powershell
Select-String -Path logs\scraper.log -Pattern "ERROR"
```

### **Watch logs live:**
```powershell
Get-Content logs\scraper.log -Wait -Tail 50
```

---

## 📁 File Locations

| Item | Location |
|------|----------|
| Server script | `extension/backend/api_server.py` |
| Config file | `extension/backend/config.ini` |
| Log file | `extension/backend/logs/scraper.log` |
| Cookies | `extension/backend/playwright_cookies.json` |
| Check script | `extension/backend/check_logs.ps1` |

---

## 🎯 Current Configuration

From your `config.ini`:
```ini
[LOGGING]
level = DEBUG              ← Maximum verbosity
log_to_file = true         ← File logging enabled
log_file = ./logs/scraper.log
max_log_size = 10485760    ← 10 MB max file size
backup_count = 3           ← Keep 3 backup files
```

**This is optimal for debugging!** ✅

---

## ❓ FAQ

### **Q: Why don't I see "File logging enabled" at server startup?**
**A:** This is correct! The message appears when **scraping starts**, not when the server starts. The `ExtensionScraper` (which sets up file logging) is only created when you click "Start Scraping".

### **Q: What is `user_flow.json` in my browser network tab?**
**A:** It's a Twitter internal tracking endpoint. Completely normal and safely ignored by the scraper. See `DEBUGGING_GUIDE.md` for details.

### **Q: Log file not being created?**
**A:** Make sure you've:
1. Started scraping (not just started the server)
2. The `logs/` directory exists
3. `log_to_file = true` in config.ini

### **Q: How do I know if tweets are being scraped?**
**A:** Check for these in logs:
- `🔍 API Call: HomeTimeline`
- `Extracted X tweets from this batch`
- `Scroll N: +X NEW tweets`

---

## 🚀 Next Steps

1. ✅ Server is running (you're here)
2. ⏳ **Start scraping** from Chrome extension
3. ⏳ Watch terminal for "File logging enabled"
4. ⏳ Run `.\check_logs.ps1` to verify
5. ⏳ Check `logs\scraper.log` for detailed logs

---

**Everything is configured correctly! Just start scraping to activate file logging.** 🎉

