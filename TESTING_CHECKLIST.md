# Testing Checklist for Twitter/X Scraper Extension

Use this checklist to verify the extension works correctly.

## Pre-Testing Setup

- [ ] Python 3.11+ installed
- [ ] Twitter/X account active
- [ ] Chrome browser installed
- [ ] Playwright chromium installed (`playwright install chromium`)
- [ ] All dependencies installed (`pip install -r requirements.txt`)
- [ ] Twitter credentials in `config.ini`

## Backend Server Testing

### 1. Start Backend Server

```bash
cd extension/backend
python api_server.py
```

**Expected Output**:
```
Starting Twitter/X Scraper API Server...
Server running on http://localhost:5000
API Endpoints:
  POST   /api/scrape/start  - Start scraping
  ...
```

- [ ] Server starts without errors
- [ ] No import errors
- [ ] Listening on port 5000

### 2. Test Health Endpoint

In browser or curl:
```bash
curl http://localhost:5000/api/health
```

**Expected**: `{"status":"ok","message":"API server is running"}`

- [ ] Health check returns 200 OK
- [ ] JSON response received

## Extension Installation Testing

### 1. Load Extension

1. Open Chrome → `chrome://extensions/`
2. Enable "Developer mode"
3. Click "Load unpacked"
4. Select `extension/chrome-extension/` folder

- [ ] Extension loads without errors
- [ ] Extension icon appears in toolbar
- [ ] No console errors in extension

### 2. Click Extension Icon

- [ ] Popup window opens (400x500px)
- [ ] UI renders correctly
- [ ] No JavaScript errors in console

## UI Component Testing

### 1. Server Status Indicator

- [ ] Shows "Checking server..." initially
- [ ] Changes to "Server connected" (green dot) when backend is running
- [ ] Shows "Server offline" (red dot) when backend is stopped

### 2. Form Elements

- [ ] Consent checkbox present and clickable
- [ ] Max posts slider works (100-5000)
- [ ] Slider value updates as you drag
- [ ] "Exclude Retweets" checkbox works
- [ ] "Exclude Replies" checkbox works

### 3. Button States

- [ ] "Start Scraping" disabled when consent unchecked
- [ ] "Start Scraping" enabled when consent checked + server online
- [ ] "Stop" button disabled initially
- [ ] "Export JSON" disabled initially
- [ ] "Clear Data" disabled initially

## Scraping Flow Testing

### 1. Start Scraping

1. Check consent checkbox
2. Set max posts to 100 (for quick test)
3. Click "Start Scraping"

**Expected**:
- [ ] Status changes to "Scraping in progress..."
- [ ] Progress bar appears
- [ ] Progress count shows "0/100"
- [ ] "Start" button disabled
- [ ] "Stop" button enabled
- [ ] Backend terminal shows scraping logs

### 2. Monitor Progress

Wait and watch:

- [ ] Progress count increases (e.g., "25/100")
- [ ] Progress bar fills up
- [ ] Percentage updates (e.g., "25.0%")
- [ ] No errors in console
- [ ] Backend logs show tweet collection

### 3. Completion

Wait for scraping to complete:

- [ ] Status changes to "Scraping completed!"
- [ ] Progress shows final count (e.g., "100/100")
- [ ] Progress bar at 100%
- [ ] "Export JSON" button enabled
- [ ] "Clear Data" button enabled
- [ ] "Start" button re-enabled

## Data Export Testing

### 1. Export JSON

Click "Export JSON" button:

- [ ] Browser download dialog appears
- [ ] File named `twitter-timeline-[timestamp].json` downloads
- [ ] File size > 0 bytes

### 2. Verify JSON Structure

Open downloaded file:

- [ ] Valid JSON (opens in text editor)
- [ ] Contains `platform: "twitter"`
- [ ] Contains `total_posts` field
- [ ] Contains `posts` array
- [ ] Posts have required fields:
  - [ ] `id`
  - [ ] `text`
  - [ ] `author` object
  - [ ] `reactions` object
  - [ ] `post_url`
  - [ ] `timestamp`

### 3. Data Quality

Check a few posts:

- [ ] Text content present
- [ ] Author username present
- [ ] Post URLs are valid
- [ ] Timestamps in proper ISO format

## Filter Testing

### 1. Test Retweet Filter

1. Clear data
2. Check "Exclude Retweets"
3. Start scraping (100 posts)
4. Export JSON
5. Verify: `"is_retweet": false` for all posts

- [ ] No retweets in exported data

### 2. Test Reply Filter

1. Clear data
2. Check "Exclude Replies"
3. Start scraping (100 posts)
4. Export JSON
5. Verify: `"is_reply": false` for all posts

- [ ] No replies in exported data

## Error Handling Testing

### 1. Server Offline

1. Stop backend server
2. Refresh extension popup

- [ ] Status shows "Server offline" (red)
- [ ] "Start" button disabled
- [ ] Error message displayed

### 2. Invalid Credentials

1. Edit `config.ini` with wrong password
2. Restart backend
3. Try to start scraping

- [ ] Error appears in backend logs
- [ ] Extension shows error message
- [ ] Status changes to "Error occurred"

### 3. Stop Scraping

1. Start scraping (large count like 1000)
2. Click "Stop" button after a few seconds

- [ ] Scraping stops
- [ ] Status updates to "Scraping stopped"
- [ ] Current progress saved
- [ ] Can export partial data

## Clear Data Testing

### 1. Clear After Scraping

1. Complete a scraping session
2. Click "Clear Data"
3. Confirm in dialog

- [ ] Confirmation dialog appears
- [ ] Data cleared after confirmation
- [ ] Tweet count resets to 0
- [ ] Progress bar resets
- [ ] "Export" button disabled
- [ ] "Clear" button disabled

## Session Persistence Testing

### 1. Close and Reopen Extension

1. Set max posts to 500
2. Close popup
3. Reopen popup

- [ ] Max posts value remembered
- [ ] Consent checkbox state remembered
- [ ] Filter settings remembered

### 2. Backend Restart

1. Complete a scraping session
2. Close backend server
3. Restart backend server
4. Reopen extension

- [ ] Previous data cleared (fresh start)
- [ ] Extension reconnects successfully

## Performance Testing

### 1. Small Dataset (100 posts)

- [ ] Completes in < 5 minutes
- [ ] No memory leaks
- [ ] UI remains responsive

### 2. Medium Dataset (500 posts)

- [ ] Completes in < 15 minutes
- [ ] Progress updates smoothly
- [ ] No browser freezing

### 3. Large Dataset (1000 posts)

- [ ] Completes in < 30 minutes
- [ ] Memory usage acceptable
- [ ] Can export large JSON file

## Browser Compatibility

Test in different Chrome-based browsers:

- [ ] Google Chrome
- [ ] Microsoft Edge
- [ ] Brave Browser

## Final Verification

- [ ] All features work as documented
- [ ] No console errors during normal use
- [ ] Data export is complete and accurate
- [ ] Privacy controls work (consent, clear data)
- [ ] Settings persist across sessions
- [ ] Error handling is user-friendly
- [ ] Documentation matches actual behavior

## Known Issues to Note

Document any issues found:

1. _______________________________________________
2. _______________________________________________
3. _______________________________________________

## Test Results Summary

- **Tests Passed**: ___ / ___
- **Tests Failed**: ___ / ___
- **Issues Found**: ___ (list above)
- **Overall Status**: ☐ Pass ☐ Fail

## Notes

Add any additional observations:

_________________________________________________
_________________________________________________
_________________________________________________

---

**Tester**: ________________  
**Date**: ________________  
**Browser Version**: ________________  
**Python Version**: ________________

