"""
Extension backend module - simplified for Chrome extension use.
No AI analysis, no proxy support.
"""

from .config_manager import ConfigManager
from .twitter_session import TwitterSession
from .playwright_scraper import PlaywrightScraper
from .extension_scraper import ExtensionScraper
from .checkpoint_manager import CheckpointManager
from .progress_manager import ProgressManager
from .exceptions import (
    XScraperError,
    AuthenticationError,
    SessionExpiredError,
    InvalidCredentialsError,
    RateLimitError,
    BotDetectionError,
    NetworkError,
    PageLoadError,
    ScrapingError,
    TweetExtractionError,
    NoTweetsFoundError,
    ConfigurationError,
    InvalidConfigError,
    MissingConfigError,
    CheckpointError
)
from .decorators import retry_on_network_error, handle_rate_limit, log_errors

__all__ = [
    "ConfigManager",
    "TwitterSession",
    "PlaywrightScraper",
    "ExtensionScraper",
    "CheckpointManager",
    "ProgressManager",
    "XScraperError",
    "AuthenticationError",
    "SessionExpiredError",
    "InvalidCredentialsError",
    "RateLimitError",
    "BotDetectionError",
    "NetworkError",
    "PageLoadError",
    "ScrapingError",
    "TweetExtractionError",
    "NoTweetsFoundError",
    "ConfigurationError",
    "InvalidConfigError",
    "MissingConfigError",
    "CheckpointError",
    "retry_on_network_error",
    "handle_rate_limit",
    "log_errors"
]