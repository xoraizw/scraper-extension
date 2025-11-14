# Quick Setup Guide

## 🚀 5-Minute Setup

### Step 1: Install Python Dependencies (2 minutes)

```bash
cd extension/backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

### Step 2: Configure Twitter Credentials (1 minute)

Edit `extension/backend/config.ini`:

```ini
[TWITTER]
username = your_twitter_handle
email = your@email.com
password = your_password
```

### Step 3: Install Chrome Extension (1 minute)

1. Open Chrome → `chrome://extensions/`
2. Enable "Developer mode"
3. Click "Load unpacked"
4. Select `extension/chrome-extension/` folder

### Step 4: Start Backend Server (30 seconds)

```bash
cd extension/backend
python api_server.py
```

### Step 5: Use Extension (30 seconds)

1. Click extension icon
2. Check consent box
3. Click "Start Scraping"
4. Wait for completion
5. Click "Export JSON"

## ✅ Verification

- [ ] Python 3.11+ installed
- [ ] Playwright chromium installed
- [ ] config.ini has Twitter credentials
- [ ] Extension loaded in Chrome
- [ ] Backend server running (green indicator)
- [ ] Can start scraping

## ❓ Need Help?

See full [README.md](README.md) for:
- Troubleshooting
- Detailed configuration
- API documentation
- Privacy information

---

**⚠️ Remember:** Keep backend server running while using extension!

