/**
 * Background service worker for Twitter/X Timeline Scraper
 * Handles background tasks and communication with popup
 */

console.log('Twitter/X Scraper service worker loaded');

// Listen for messages from popup
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  console.log('Received message:', request);

  if (request.action === 'ping') {
    sendResponse({ status: 'ok' });
  }

  // Handle async responses
  if (request.action === 'checkServer') {
    checkServerHealth().then(isRunning => {
      sendResponse({ isRunning });
    }).catch(error => {
      sendResponse({ isRunning: false, error: error.message });
    });
    return true; // Keep message channel open for async response
  }

  return false;
});

/**
 * Check if backend server is running
 */
async function checkServerHealth() {
  try {
    const response = await fetch('http://localhost:5000/api/health');
    return response.ok;
  } catch (error) {
    console.error('Server health check failed:', error);
    return false;
  }
}

// Listen for extension installation
chrome.runtime.onInstalled.addListener((details) => {
  if (details.reason === 'install') {
    console.log('Extension installed');
    // Set default storage values
    chrome.storage.local.set({
      settings: {
        maxPosts: 1000,
        excludeRetweets: false,
        excludeReplies: false,
        consentGiven: false
      }
    });
  } else if (details.reason === 'update') {
    console.log('Extension updated');
  }
});

// Handle extension startup
chrome.runtime.onStartup.addListener(() => {
  console.log('Extension started');
});

