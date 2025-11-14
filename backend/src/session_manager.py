"""
Session Manager for multi-session scraping.
Tracks session history, schedules next sessions, and manages progress.
"""
import time
import random
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class ScrapingSession:
    """Data class for a single scraping session."""
    session_number: int
    tweets_scraped: int
    duration_seconds: float
    started_at: str
    completed_at: str
    next_session_delay: Optional[int] = None  # Minutes until next session
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SessionManager:
    """Manages multiple scraping sessions to avoid rate limits."""
    
    def __init__(self, tweets_per_session: int = 70, total_target: int = 1000, 
                 delay_min: int = 10, delay_max: int = 15, max_sessions: int = 20):
        """
        Initialize session manager.
        
        Args:
            tweets_per_session: Target tweets per session (default: 70)
            total_target: Total tweets to collect across all sessions
            delay_min: Minimum minutes between sessions
            delay_max: Maximum minutes between sessions
            max_sessions: Maximum number of sessions to run
        """
        self.tweets_per_session = tweets_per_session
        self.total_target = total_target
        self.delay_min = delay_min
        self.delay_max = delay_max
        self.max_sessions = max_sessions
        
        self.sessions: List[ScrapingSession] = []
        self.total_tweets_collected = 0
        self.is_running = False
        self.next_session_time: Optional[float] = None  # Unix timestamp
        self.session_start_time: Optional[float] = None
        
    def start_session(self, session_number: int) -> None:
        """Mark the start of a new session."""
        self.session_start_time = time.time()
        self.is_running = True
        
    def complete_session(self, tweets_scraped: int) -> ScrapingSession:
        """
        Complete the current session and create session record.
        
        Args:
            tweets_scraped: Number of tweets scraped in this session
            
        Returns:
            ScrapingSession object with session details
        """
        if self.session_start_time is None:
            self.session_start_time = time.time()
            
        duration = time.time() - self.session_start_time
        session_number = len(self.sessions) + 1
        
        # Calculate delay until next session (in minutes)
        next_delay_minutes = None
        if not self.is_target_reached(tweets_scraped):
            next_delay_minutes = random.randint(self.delay_min, self.delay_max)
            self.next_session_time = time.time() + (next_delay_minutes * 60)
        
        session = ScrapingSession(
            session_number=session_number,
            tweets_scraped=tweets_scraped,
            duration_seconds=round(duration, 1),
            started_at=datetime.fromtimestamp(self.session_start_time).isoformat(),
            completed_at=datetime.now().isoformat(),
            next_session_delay=next_delay_minutes
        )
        
        self.sessions.append(session)
        self.total_tweets_collected += tweets_scraped
        self.is_running = False
        self.session_start_time = None
        
        return session
    
    def is_target_reached(self, additional_tweets: int = 0) -> bool:
        """Check if we've reached the target tweet count."""
        return (self.total_tweets_collected + additional_tweets) >= self.total_target
    
    def should_start_next_session(self) -> bool:
        """Check if it's time to start the next session."""
        if self.next_session_time is None:
            return False
        return time.time() >= self.next_session_time
    
    def get_time_until_next_session(self) -> Optional[int]:
        """
        Get seconds until next session starts.
        
        Returns:
            Seconds remaining, or None if no session scheduled
        """
        if self.next_session_time is None:
            return None
        
        remaining = self.next_session_time - time.time()
        return max(0, int(remaining))
    
    def get_session_history(self) -> List[Dict[str, Any]]:
        """Get history of all completed sessions."""
        return [session.to_dict() for session in self.sessions]
    
    def get_status(self) -> Dict[str, Any]:
        """Get current session manager status."""
        return {
            'is_running': self.is_running,
            'total_tweets_collected': self.total_tweets_collected,
            'total_target': self.total_target,
            'sessions_completed': len(self.sessions),
            'max_sessions': self.max_sessions,
            'next_session_in_seconds': self.get_time_until_next_session(),
            'is_target_reached': self.is_target_reached(),
            'session_history': self.get_session_history()
        }
    
    def reset(self) -> None:
        """Reset the session manager."""
        self.sessions = []
        self.total_tweets_collected = 0
        self.is_running = False
        self.next_session_time = None
        self.session_start_time = None
    
    def can_start_new_session(self) -> bool:
        """Check if a new session can be started."""
        if self.is_running:
            return False
        if self.is_target_reached():
            return False
        if len(self.sessions) >= self.max_sessions:
            return False
        return True

