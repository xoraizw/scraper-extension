# Manual Login Feature Guide

## Overview

The Twitter/X Timeline Scraper now supports **automatic fallback to manual login** when automated login fails or encounters issues.

## How It Works

### 1. **Automatic Login (First Attempt)**
   - The scraper first tries to log in automatically using your credentials from `config.ini`
   - Uses human-like interactions (mouse movements, typing delays) to avoid bot detection
   - If cookies exist from a previous session, it tries to use them first

### 2. **Manual Login Fallback (If Automatic Fails)**
   - If automatic login fails at any step, the scraper automatically switches to **Manual Login Mode**
   - A Chromium browser window opens and navigates to Twitter
   - You have **5 minutes** (configurable) to manually log in
   - The scraper monitors the page and automatically detects when you successfully reach the home page

### 3. **Cookie Saving**
   - Once you manually log in successfully, cookies are automatically saved
   - **Next time**: The scraper will use these saved cookies for automatic login
   - No need for manual login again unless cookies expire

## What You'll See

### Terminal Output (Manual Login Mode):
```
============================================================
MANUAL LOGIN MODE
============================================================
A browser window will open. Please log in manually.
You have 300 seconds to complete login.
Once you're on the home page, the scraper will detect it automatically.
============================================================
```

### During Manual Login:
1. Browser window opens at Twitter login page
2. Log in with your credentials (handle email/phone/username challenges)
3. Complete any 2FA or verification steps
4. Once you reach the home page, the scraper detects it automatically

### Success:
```
============================================================
✓✓✓ MANUAL LOGIN SUCCESSFUL! ✓✓✓
Saved 15 cookies to playwright_cookies.json
Next time, login will be automatic!
============================================================
```

## Configuration

Edit `extension/backend/config.ini`:

```ini
[TIMEOUTS]
manual_login_timeout = 300  # Time in seconds (default: 5 minutes)
```

- Increase this value if you need more time for manual login
- Decrease it if you want faster timeout

## Fallback Triggers

Manual login is triggered when:
1. Username entry fails (timeout or element not found)
2. Verification steps fail (email/phone/username challenges)
3. Password entry fails
4. Login verification fails (still on login page after attempting login)
5. Any unexpected error during automated login

## Tips for Manual Login

1. **Keep the browser window visible** - Don't minimize it
2. **Complete login normally** - No need to rush
3. **Wait for home page** - The scraper detects success automatically
4. **2FA/Verification** - Complete all steps Twitter asks for
5. **Don't close the browser** - Let the scraper control it

## Troubleshooting

### "Manual login timeout exceeded"
- **Solution**: Increase `manual_login_timeout` in `config.ini`
- Try again - you may need to complete login faster

### "Manual login also failed"
- **Solution**: Check your internet connection
- Verify Twitter is accessible
- Try restarting the backend server

### Cookies not saved
- **Solution**: Make sure you reach the actual home page (twitter.com/home)
- Look for the compose tweet button on the left sidebar

## Technical Details

- **Cookie File**: `extension/backend/playwright_cookies.json`
- **Detection Method**: 
  - Checks URL for `/home` and absence of `/login` or `/flow`
  - Looks for compose button (`SideNav_NewTweet_Button`)
- **Polling Interval**: Checks every 2 seconds

## Benefits

✅ **No more failed scraping due to login issues**  
✅ **Handles all Twitter verification challenges**  
✅ **One-time manual login, then automatic forever**  
✅ **Transparent - works seamlessly with the extension**  
✅ **Secure - credentials still stored locally**

---

**Note**: Keep the backend server running during manual login. The browser window is controlled by Playwright and should not be closed manually.

