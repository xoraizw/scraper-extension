# Quick Reference Card

## 🚀 Starting the System

```bash
# 1. Start Backend
cd extension/backend
python api_server.py

# 2. Load Extension
Chrome → chrome://extensions/ → Load unpacked → extension/chrome-extension/

# 3. Use Extension
Click icon → Check consent → Start Scraping
```

## 📁 File Locations

| What | Where |
|------|-------|
| Backend Code | `extension/backend/` |
| Extension Code | `extension/chrome-extension/` |
| Configuration | `extension/backend/config.ini` |
| Scraped Data | Downloaded as JSON |
| Documentation | `extension/README.md` |

## 🔧 Configuration

Edit `extension/backend/config.ini`:

```ini
[TWITTER]
username = your_handle
email = your@email.com
password = your_password

[SCRAPING]
max_tweets_per_session = 1000
scroll_delay_min = 2.0
scroll_delay_max = 5.0
```

## 🌐 API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/api/health` | Check server |
| POST | `/api/scrape/start` | Start scraping |
| GET | `/api/scrape/status` | Get progress |
| POST | `/api/scrape/stop` | Stop scraping |
| GET | `/api/data/export` | Get data |
| DELETE | `/api/data/clear` | Clear data |

## 🎛️ Extension Controls

- **Max Posts**: 100-5000 (slider)
- **Exclude Retweets**: Checkbox
- **Exclude Replies**: Checkbox
- **Consent**: Required to start
- **Start**: Begin scraping
- **Stop**: Halt scraping
- **Export**: Download JSON
- **Clear**: Delete all data

## 📊 Status Indicators

| Status | Meaning |
|--------|---------|
| Ready to start | Idle, can begin |
| Scraping in progress... | Currently running |
| Scraping completed! | Finished successfully |
| Error occurred | Something went wrong |
| Server connected (🟢) | Backend online |
| Server offline (🔴) | Backend not running |

## 🐛 Quick Troubleshooting

| Problem | Solution |
|---------|----------|
| Server offline | Start backend: `python api_server.py` |
| Can't start scraping | Check consent box + verify server online |
| No tweets collected | Verify Twitter credentials in config.ini |
| Extension won't load | Check Chrome console for errors |
| Login fails | Update credentials, ensure account active |

## 📦 Data Structure

```json
{
  "platform": "twitter",
  "total_posts": 1000,
  "posts": [
    {
      "text": "Tweet content",
      "author": {"username": "...", ...},
      "reactions": {"likes": 42, ...},
      "post_url": "https://...",
      "timestamp": "2025-11-07..."
    }
  ]
}
```

## ⚙️ Common Commands

```bash
# Install dependencies
pip install -r requirements.txt
playwright install chromium

# Start server
python api_server.py

# Check server (in browser/curl)
http://localhost:5000/api/health

# View logs
# Terminal where api_server.py is running
```

## 📝 File Structure

```
extension/
├── backend/
│   ├── src/          # Python modules
│   ├── api_server.py # Flask API
│   └── config.ini    # Settings
└── chrome-extension/
    ├── manifest.json # Extension config
    ├── popup/        # UI files
    ├── background/   # Service worker
    └── utils/        # Helpers
```

## 🔐 Privacy Reminders

- ✅ All data stored locally
- ✅ No cloud uploads
- ✅ You own your data
- ✅ Clear data anytime
- ✅ Consent required

## 📚 Documentation

- **Full Guide**: `README.md`
- **Quick Setup**: `SETUP_GUIDE.md`
- **Architecture**: `ARCHITECTURE.md`
- **Testing**: `TESTING_CHECKLIST.md`
- **Summary**: `PROJECT_SUMMARY.md`

## 💡 Tips

1. Start with small counts (100-500) for testing
2. Keep backend terminal visible to see logs
3. Don't scrape excessively (respect rate limits)
4. Export data regularly to avoid loss
5. Clear data between sessions for fresh start

## ⚠️ Limitations

- Backend must be running locally
- User must be logged into Twitter/X
- Subject to Twitter's rate limits
- ~1000-2000 recent posts from timeline
- No pause/resume functionality

## 🆘 Getting Help

1. Check `README.md` troubleshooting section
2. Review backend terminal logs
3. Check Chrome console (F12) for errors
4. Verify configuration in `config.ini`
5. Ensure Twitter account is active and logged in

---

**Keep this page bookmarked for quick reference!**

