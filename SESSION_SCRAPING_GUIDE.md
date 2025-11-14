# Session-Based Scraping Guide

## 🎯 **Overview**

The scraper now uses **session-based scraping** to avoid Twitter's rate limits. Instead of scraping 1000 tweets in one go, it breaks the work into multiple small sessions with breaks in between.

---

## 🔄 **How It Works**

### **The Problem**
Twitter detects and blocks excessive scrolling in a single session. If you try to scrape 1000 tweets at once, Twitter stops showing new tweets after ~400-500.

### **The Solution**
**Multiple short sessions with breaks:**

```
Session 1: Scrape ~70 tweets (2-3 minutes)
    ↓
Wait 10-15 minutes (random)
    ↓
Session 2: Scrape ~70 tweets (2-3 minutes)
    ↓
Wait 10-15 minutes (random)
    ↓
...continue until 1000 tweets collected...
```

---

## ⚙️ **Configuration**

### **Settings in `config.ini`**

```ini
[SESSION]
enable_session_mode = true      # Enable session-based scraping
tweets_per_session = 70          # Target tweets per session
total_target_tweets = 1000       # Total tweets to collect
session_delay_min = 10           # Minimum minutes between sessions
session_delay_max = 15           # Maximum minutes between sessions
max_sessions = 20                # Maximum sessions to run
```

### **What Each Setting Does**

| Setting | Default | Description |
|---------|---------|-------------|
| `enable_session_mode` | `true` | Turn session mode on/off |
| `tweets_per_session` | `70` | ~2 GraphQL responses worth of tweets |
| `total_target_tweets` | `1000` | Stop when this many tweets collected |
| `session_delay_min` | `10` | Minimum wait (minutes) |
| `session_delay_max` | `15` | Maximum wait (minutes) |
| `max_sessions` | `20` | Safety limit (20 sessions × 70 = 1400 tweets max) |

---

## 📊 **Extension UI - What You'll See**

### **1. Overall Progress Bar**
```
Progress: 245/1000 (24.5%)
[████░░░░░░░░░░░░] 24.5%
```
Shows total tweets across ALL sessions.

### **2. Session Progress**
```
┌─────────────────────────────┐
│ Session Progress            │
├─────────────────────────────┤
│ Current Session:    4/20    │
│ This Session:       35 tweets│
│ Total Collected:    245/1000│
└─────────────────────────────┘
```

### **3. Countdown Timer**
When waiting between sessions:
```
┌─────────────────────────────┐
│ Next session in:  10:23     │
└─────────────────────────────┘
```
Updates every second!

### **4. Session History Table**
```
┌───┬────────┬──────────┬──────────┐
│ # │ Tweets │ Duration │ Interval │
├───┼────────┼──────────┼──────────┤
│ 1 │   68   │   142s   │   12m    │
│ 2 │   72   │   156s   │   14m    │
│ 3 │   70   │   148s   │   11m    │
│ 4 │   35   │   Running│    -     │
└───┴────────┴──────────┴──────────┘
```

---

## 🚀 **Usage**

### **Starting Scraping**

1. **Set total target** in extension (e.g., 1000 tweets)
2. **Click "Start Scraping"**
3. **Watch it run**:
   - Session 1 starts automatically
   - Scrapes ~70 tweets
   - Shows countdown (10-15 minutes)
   - Session 2 starts automatically
   - ...repeats until 1000 tweets collected

### **While Running**

You can:
- ✅ **Close the extension popup** - scraping continues in background
- ✅ **Check progress anytime** - reopen popup to see status
- ✅ **Stop scraping** - click "Stop" button
- ✅ **Leave computer** - it runs automatically

You **DON'T** need to:
- ❌ Keep popup open
- ❌ Keep browser tab open
- ❌ Manually start each session

### **When Complete**

After all sessions finish:
- Status shows: "Scraping completed!"
- Total shows: "1000/1000 (100%)"
- Click "Export JSON" to download

---

## ⏱️ **Time Estimates**

### **For 1000 Tweets**

```
Sessions needed: 1000 / 70 = ~15 sessions
Time per session: ~2-3 minutes scraping
Time between sessions: 10-15 minutes waiting

Total time: (15 sessions × 3 min) + (14 waits × 12.5 min)
          = 45 min + 175 min
          = ~3.5 hours
```

**Yes, it takes longer, but:**
- ✅ Avoids Twitter detection
- ✅ Reliable - won't stop at 400 tweets
- ✅ Runs automatically
- ✅ You can leave it running

### **For 500 Tweets (Faster)**

```
Sessions: ~8 sessions
Time: (8 × 3) + (7 × 12.5) = 24 + 87.5 = ~2 hours
```

---

## 📋 **Export JSON Structure**

The downloaded JSON now includes session history:

```json
{
  "metadata": {
    "platform": "twitter",
    "captured_at": "2025-11-09T15:30:00Z",
    "scraping_started": "2025-11-09T12:00:00Z",
    "scraping_completed": "2025-11-09T15:30:00Z",
    "scraping_duration_seconds": 12600,
    "session_mode_used": true
  },
  "posts": [
    // ... 1000 tweets ...
  ],
  "summary": {
    "total_tweets_scraped": 1000,
    "tweets_with_images": 350,
    "tweets_with_videos": 50,
    "retweets": 100,
    "replies": 200,
    "original_tweets": 700
  },
  "session_history": {
    "sessions_completed": 15,
    "sessions": [
      {
        "session_number": 1,
        "tweets_scraped": 68,
        "duration_seconds": 142.3,
        "started_at": "2025-11-09T12:00:00Z",
        "completed_at": "2025-11-09T12:02:22Z",
        "next_session_delay": 12
      },
      {
        "session_number": 2,
        "tweets_scraped": 72,
        "duration_seconds": 156.1,
        "started_at": "2025-11-09T12:14:22Z",
        "completed_at": "2025-11-09T12:16:58Z",
        "next_session_delay": 14
      },
      // ... more sessions ...
    ]
  }
}
```

---

## 🎛️ **Customization**

### **For Faster Scraping (Less Safe)**
```ini
tweets_per_session = 100         # More tweets per session
session_delay_min = 5            # Shorter breaks
session_delay_max = 8
```
**Risk:** Higher chance of detection

### **For Safer Scraping (Slower)**
```ini
tweets_per_session = 50          # Fewer tweets per session
session_delay_min = 15           # Longer breaks
session_delay_max = 20
```
**Risk:** Takes much longer

### **Recommended (Default)**
```ini
tweets_per_session = 70          # Sweet spot
session_delay_min = 10           # Reasonable wait
session_delay_max = 15
```
**Balance:** Safe and practical

---

## 🐛 **Troubleshooting**

### **Session stops early (< 70 tweets)?**

**Check terminal logs:**
```
Session 1 completed: 35 tweets in 89.5s
```

**Possible causes:**
- Twitter has limited new content
- Your timeline is short
- Too many filtered items

**Solution:** This is normal. The session will collect whatever's available (30-80 tweets per session is normal).

### **Countdown not showing?**

**Check:**
1. Is session mode enabled in config?
   ```
   enable_session_mode = true
   ```
2. Did first session complete successfully?
3. Check terminal for: "Waiting X minutes until next session..."

### **Sessions not running automatically?**

**Check terminal logs:**
- Should see: "STARTING SESSION X/20"
- If not, check for errors

### **Want to disable session mode?**

Set in `config.ini`:
```ini
enable_session_mode = false
```

The scraper will go back to single-session mode.

---

## 📈 **Progress Tracking**

### **Live Updates**

The extension updates every 2 seconds:
- ✅ Current session number
- ✅ Tweets in current session
- ✅ Total tweets across all sessions
- ✅ Countdown timer (during wait)
- ✅ Session history table

### **What You See During Scraping**

**Session 1 (Running):**
```
Status: Scraping in progress...
Progress: 35/1000 (3.5%)

Current Session: 1/20
This Session: 35 tweets
Total Collected: 35/1000
```

**Between Sessions (Waiting):**
```
Status: Waiting for next session...
Progress: 70/1000 (7.0%)

Next session in: 11:45

Session History:
#  Tweets  Duration  Interval
1    68      142s      12m
```

**Session 2 (Running):**
```
Status: Scraping in progress...
Progress: 105/1000 (10.5%)

Current Session: 2/20
This Session: 35 tweets
Total Collected: 105/1000

Session History:
#  Tweets  Duration  Interval
1    68      142s      12m
2    35      Running    -
```

---

## 💡 **Pro Tips**

1. **Leave it running overnight** - perfect for collecting 2000-3000 tweets
2. **Check back periodically** - reopen popup to see progress
3. **Export anytime** - can export partial data while still running
4. **Session history persists** - remains visible until you clear data
5. **Automatic retry** - if a session fails, it continues to next

---

## 🎯 **Summary**

| Feature | Benefit |
|---------|---------|
| Multi-session | Avoids Twitter rate limits |
| Automatic waiting | No manual intervention needed |
| Live countdown | Know exactly when next session starts |
| Session history | See all past sessions at a glance |
| Cumulative progress | Track total across all sessions |
| Reliable | Actually reaches 1000 tweets! |

---

## 📝 **Quick Start**

1. **Check config** - `enable_session_mode = true`
2. **Set target** - e.g., 1000 tweets in extension
3. **Start scraping** - click the button
4. **Go do something else** - it runs automatically
5. **Come back later** - check progress in popup
6. **Export data** - when complete

---

**The scraper will now reliably collect 1000 tweets by running multiple sessions automatically!** 🚀

