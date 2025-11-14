/**
 * API communication utility for Chrome Extension
 * Handles all communication with the Python Flask backend
 */

const API_BASE_URL = 'http://localhost:5000/api';

/**
 * Make an API request
 * @param {string} endpoint - API endpoint path
 * @param {string} method - HTTP method
 * @param {object} data - Request body data
 * @returns {Promise<object>} Response data
 */
async function apiRequest(endpoint, method = 'GET', data = null) {
  const url = `${API_BASE_URL}${endpoint}`;
  const options = {
    method: method,
    headers: {
      'Content-Type': 'application/json'
    }
  };

  if (data && (method === 'POST' || method === 'PUT')) {
    options.body = JSON.stringify(data);
  }

  try {
    const response = await fetch(url, options);
    const responseData = await response.json();

    if (!response.ok) {
      throw new Error(responseData.error || `HTTP error! status: ${response.status}`);
    }

    return responseData;
  } catch (error) {
    console.error(`API request failed: ${endpoint}`, error);
    throw error;
  }
}

/**
 * Check if the API server is running
 * @returns {Promise<boolean>} True if server is running
 */
async function checkServerHealth() {
  try {
    await apiRequest('/health');
    return true;
  } catch (error) {
    return false;
  }
}

/**
 * Start scraping with specified parameters
 * @param {object} params - Scraping parameters
 * @returns {Promise<object>} Response data
 */
async function startScraping(params) {
  return apiRequest('/scrape/start', 'POST', params);
}

/**
 * Get current scraping status
 * @returns {Promise<object>} Status data
 */
async function getStatus() {
  return apiRequest('/scrape/status');
}

/**
 * Stop ongoing scraping
 * @returns {Promise<object>} Response data
 */
async function stopScraping() {
  return apiRequest('/scrape/stop', 'POST');
}

/**
 * Export scraped data
 * @returns {Promise<object>} Exported data
 */
async function exportData() {
  return apiRequest('/data/export');
}

/**
 * Clear all scraped data
 * @returns {Promise<object>} Response data
 */
async function clearData() {
  return apiRequest('/data/clear', 'DELETE');
}

/**
 * Get count of scraped posts
 * @returns {Promise<object>} Count data
 */
async function getDataCount() {
  return apiRequest('/data/count');
}

// Export functions for use in other scripts
if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    checkServerHealth,
    startScraping,
    getStatus,
    stopScraping,
    exportData,
    clearData,
    getDataCount
  };
}

