/**
 * Popup UI Logic for Twitter/X Timeline Scraper
 */

// Note: API_BASE_URL is defined in utils/api.js

// UI Elements
let consentCheckbox, maxPostsSlider, maxPostsValue;
let excludeRetweetsCheckbox, excludeRepliesCheckbox;
let startBtn, stopBtn, exportBtn, clearBtn;
let statusText, progressContainer, progressFill, progressCount, progressPercentage;
let errorDisplay, errorMessage;
let serverStatusIndicator, serverStatusText;

// Session UI Elements
let sessionInfoSection, currentSessionNumber, currentSessionTweets, totalSessionTweets;
let nextSessionCountdown, countdownTimer;
let sessionHistoryContainer, sessionHistoryBody;

// State
let statusCheckInterval = null;
let isServerOnline = false;

/**
 * Initialize the popup
 */
document.addEventListener('DOMContentLoaded', async () => {
  console.log('Popup loaded');
  
  // Get UI elements
  consentCheckbox = document.getElementById('consent-checkbox');
  maxPostsSlider = document.getElementById('max-posts');
  maxPostsValue = document.getElementById('max-posts-value');
  excludeRetweetsCheckbox = document.getElementById('exclude-retweets');
  excludeRepliesCheckbox = document.getElementById('exclude-replies');
  
  startBtn = document.getElementById('start-btn');
  stopBtn = document.getElementById('stop-btn');
  exportBtn = document.getElementById('export-btn');
  clearBtn = document.getElementById('clear-btn');
  
  statusText = document.getElementById('status-text');
  progressContainer = document.getElementById('progress-container');
  progressFill = document.getElementById('progress-fill');
  progressCount = document.getElementById('progress-count');
  progressPercentage = document.getElementById('progress-percentage');
  
  errorDisplay = document.getElementById('error-display');
  errorMessage = document.getElementById('error-message');
  
  serverStatusIndicator = document.getElementById('server-status');
  serverStatusText = serverStatusIndicator.querySelector('.status-text');
  
  // Session UI elements
  sessionInfoSection = document.getElementById('session-info-section');
  currentSessionNumber = document.getElementById('current-session-number');
  currentSessionTweets = document.getElementById('current-session-tweets');
  totalSessionTweets = document.getElementById('total-session-tweets');
  nextSessionCountdown = document.getElementById('next-session-countdown');
  countdownTimer = document.getElementById('countdown-timer');
  sessionHistoryContainer = document.getElementById('session-history-container');
  sessionHistoryBody = document.getElementById('session-history-body');
  
  // Load saved settings
  await loadSettings();
  
  // Setup event listeners
  setupEventListeners();
  
  // Check server status
  await checkServerStatus();
  
  // Get initial scraping status
  await updateScrapingStatus();
  
  // Start periodic status updates
  startStatusUpdates();
});

/**
 * Load saved settings from storage
 */
async function loadSettings() {
  try {
    const result = await chrome.storage.local.get('settings');
    const settings = result.settings || {};
    
    maxPostsSlider.value = settings.maxPosts || 1000;
    maxPostsValue.textContent = maxPostsSlider.value;
    excludeRetweetsCheckbox.checked = settings.excludeRetweets || false;
    excludeRepliesCheckbox.checked = settings.excludeReplies || false;
    consentCheckbox.checked = settings.consentGiven || false;
    
    updateStartButtonState();
  } catch (error) {
    console.error('Failed to load settings:', error);
  }
}

/**
 * Save settings to storage
 */
async function saveSettings() {
  try {
    const settings = {
      maxPosts: parseInt(maxPostsSlider.value),
      excludeRetweets: excludeRetweetsCheckbox.checked,
      excludeReplies: excludeRepliesCheckbox.checked,
      consentGiven: consentCheckbox.checked
    };
    
    await chrome.storage.local.set({ settings });
  } catch (error) {
    console.error('Failed to save settings:', error);
  }
}

/**
 * Setup event listeners
 */
function setupEventListeners() {
  // Slider update
  maxPostsSlider.addEventListener('input', (e) => {
    maxPostsValue.textContent = e.target.value;
  });
  
  // Save settings on change
  consentCheckbox.addEventListener('change', () => {
    saveSettings();
    updateStartButtonState();
  });
  
  maxPostsSlider.addEventListener('change', saveSettings);
  excludeRetweetsCheckbox.addEventListener('change', saveSettings);
  excludeRepliesCheckbox.addEventListener('change', saveSettings);
  
  // Button handlers
  startBtn.addEventListener('click', handleStartScraping);
  stopBtn.addEventListener('click', handleStopScraping);
  exportBtn.addEventListener('click', handleExportData);
  clearBtn.addEventListener('click', handleClearData);
}

/**
 * Check if backend server is running
 */
async function checkServerStatus() {
  try {
    const response = await fetch(`${API_BASE_URL}/health`);
    isServerOnline = response.ok;
    
    if (isServerOnline) {
      serverStatusIndicator.classList.add('online');
      serverStatusIndicator.classList.remove('offline');
      serverStatusText.textContent = 'Server connected';
    } else {
      serverStatusIndicator.classList.add('offline');
      serverStatusIndicator.classList.remove('online');
      serverStatusText.textContent = 'Server offline';
    }
  } catch (error) {
    isServerOnline = false;
    serverStatusIndicator.classList.add('offline');
    serverStatusIndicator.classList.remove('online');
    serverStatusText.textContent = 'Server offline';
  }
  
  updateStartButtonState();
  return isServerOnline;
}

/**
 * Update start button state
 */
function updateStartButtonState() {
  const canStart = consentCheckbox.checked && isServerOnline;
  startBtn.disabled = !canStart;
}

/**
 * Start scraping
 */
async function handleStartScraping() {
  hideError();
  
  try {
    const params = {
      max_posts: parseInt(maxPostsSlider.value),
      exclude_retweets: excludeRetweetsCheckbox.checked,
      exclude_replies: excludeRepliesCheckbox.checked
    };
    
    const response = await fetch(`${API_BASE_URL}/scrape/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params)
    });
    
    const data = await response.json();
    
    if (!response.ok) {
      throw new Error(data.error || 'Failed to start scraping');
    }
    
    console.log('Scraping started:', data);
    
    // Update UI
    startBtn.disabled = true;
    stopBtn.disabled = false;
    progressContainer.style.display = 'block';
    
    // Start checking status more frequently
    if (statusCheckInterval) {
      clearInterval(statusCheckInterval);
    }
    statusCheckInterval = setInterval(updateScrapingStatus, 1000);
    
  } catch (error) {
    showError(error.message);
  }
}

/**
 * Stop scraping
 */
async function handleStopScraping() {
  try {
    const response = await fetch(`${API_BASE_URL}/scrape/stop`, {
      method: 'POST'
    });
    
    const data = await response.json();
    
    if (!response.ok) {
      throw new Error(data.error || 'Failed to stop scraping');
    }
    
    console.log('Scraping stopped:', data);
    await updateScrapingStatus();
    
  } catch (error) {
    showError(error.message);
  }
}

/**
 * Export scraped data
 */
async function handleExportData() {
  try {
    const response = await fetch(`${API_BASE_URL}/data/export`);
    const data = await response.json();
    
    if (!response.ok) {
      throw new Error(data.error || 'Failed to export data');
    }
    
    // Download as JSON file
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `twitter-timeline-${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    
    console.log('Data exported successfully');
    
  } catch (error) {
    showError(error.message);
  }
}

/**
 * Clear scraped data
 */
async function handleClearData() {
  if (!confirm('Are you sure you want to clear all scraped data? This cannot be undone.')) {
    return;
  }
  
  try {
    const response = await fetch(`${API_BASE_URL}/data/clear`, {
      method: 'DELETE'
    });
    
    const data = await response.json();
    
    if (!response.ok) {
      throw new Error(data.error || 'Failed to clear data');
    }
    
    console.log('Data cleared:', data);
    await updateScrapingStatus();
    
  } catch (error) {
    showError(error.message);
  }
}

/**
 * Update scraping status from server
 */
async function updateScrapingStatus() {
  try {
    const response = await fetch(`${API_BASE_URL}/scrape/status`);
    const data = await response.json();
    
    if (!response.ok) {
      throw new Error('Failed to get status');
    }
    
    // Update status text
    const status = data.status;
    statusText.textContent = getStatusText(status);
    statusText.className = status;
    
    // Update progress
    if (status === 'running' || status === 'completed' || status === 'waiting_next_session') {
      progressContainer.style.display = 'block';
      
      const progress = data.progress;
      const percentage = progress.percentage || 0;
      
      progressFill.style.width = `${percentage}%`;
      progressCount.textContent = `${progress.tweets_scraped}/${progress.max_tweets}`;
      progressPercentage.textContent = `${percentage.toFixed(1)}%`;
    } else {
      progressContainer.style.display = 'none';
    }
    
    // Update session info if available
    if (data.session_info && data.session_info.enabled) {
      updateSessionInfo(data.session_info, status);
    } else {
      sessionInfoSection.style.display = 'none';
    }
    
    // Update button states
    startBtn.disabled = (status === 'running' || status === 'waiting_next_session') || !consentCheckbox.checked || !isServerOnline;
    stopBtn.disabled = (status !== 'running' && status !== 'waiting_next_session');
    exportBtn.disabled = (data.progress.tweets_scraped === 0);
    clearBtn.disabled = (data.progress.tweets_scraped === 0);
    
    // Show error if any
    if (data.error_message) {
      showError(data.error_message);
    } else {
      hideError();
    }
    
    // If completed or error, slow down status checks
    if (status === 'completed' || status === 'error' || status === 'idle') {
      if (statusCheckInterval) {
        clearInterval(statusCheckInterval);
        statusCheckInterval = setInterval(updateScrapingStatus, 5000);
      }
    }
    
  } catch (error) {
    console.error('Failed to update status:', error);
  }
}

/**
 * Update session information display
 */
function updateSessionInfo(sessionInfo, status) {
  sessionInfoSection.style.display = 'block';
  
  // Update current session stats
  const currentSession = sessionInfo.current_session || 0;
  const maxSessions = 20;
  currentSessionNumber.textContent = `${currentSession}/${maxSessions}`;
  currentSessionTweets.textContent = `${sessionInfo.tweets_this_session} tweets`;
  totalSessionTweets.textContent = `${sessionInfo.total_tweets_collected}/${sessionInfo.target_tweets}`;
  
  // Update countdown timer
  if (status === 'waiting_next_session' && sessionInfo.next_session_in_seconds) {
    nextSessionCountdown.style.display = 'flex';
    const seconds = sessionInfo.next_session_in_seconds;
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = seconds % 60;
    countdownTimer.textContent = `${minutes}:${remainingSeconds.toString().padStart(2, '0')}`;
  } else {
    nextSessionCountdown.style.display = 'none';
  }
  
  // Update session history table
  if (sessionInfo.session_history && sessionInfo.session_history.length > 0) {
    sessionHistoryContainer.style.display = 'block';
    updateSessionHistoryTable(sessionInfo.session_history);
  } else {
    sessionHistoryContainer.style.display = 'none';
  }
}

/**
 * Update the session history table
 */
function updateSessionHistoryTable(sessions) {
  sessionHistoryBody.innerHTML = '';
  
  sessions.forEach((session) => {
    const row = document.createElement('tr');
    
    const sessionNum = document.createElement('td');
    sessionNum.textContent = session.session_number;
    
    const tweets = document.createElement('td');
    tweets.textContent = session.tweets_scraped;
    
    const duration = document.createElement('td');
    duration.textContent = `${session.duration_seconds}s`;
    
    const interval = document.createElement('td');
    if (session.next_session_delay) {
      interval.textContent = `${session.next_session_delay}m`;
    } else {
      interval.textContent = '-';
    }
    
    row.appendChild(sessionNum);
    row.appendChild(tweets);
    row.appendChild(duration);
    row.appendChild(interval);
    
    sessionHistoryBody.appendChild(row);
  });
}

/**
 * Get human-readable status text
 */
function getStatusText(status) {
  const statusMap = {
    'idle': 'Ready to start',
    'running': 'Scraping in progress...',
    'waiting_next_session': 'Waiting for next session...',
    'completed': 'Scraping completed!',
    'error': 'Error occurred',
    'stopped': 'Scraping stopped'
  };
  return statusMap[status] || status;
}

/**
 * Start periodic status updates
 */
function startStatusUpdates() {
  // Check server status every 5 seconds
  setInterval(checkServerStatus, 5000);
  
  // Check scraping status every 5 seconds (or 1s when running)
  statusCheckInterval = setInterval(updateScrapingStatus, 5000);
}

/**
 * Show error message
 */
function showError(message) {
  errorDisplay.style.display = 'block';
  errorMessage.textContent = message;
}

/**
 * Hide error message
 */
function hideError() {
  errorDisplay.style.display = 'none';
  errorMessage.textContent = '';
}

// Cleanup on popup close
window.addEventListener('beforeunload', () => {
  if (statusCheckInterval) {
    clearInterval(statusCheckInterval);
  }
});

