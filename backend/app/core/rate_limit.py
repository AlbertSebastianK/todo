"""A small in-memory limit. Enough for one backend process; resets on restart."""

import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self, attempts: int, window_seconds: int) -> None:
        self.attempts = attempts
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def retry_after(self, key: str) -> int | None:
        """Record an attempt. Returns seconds to wait if the limit is reached."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.attempts:
                return int(self.window - (now - hits[0])) + 1
            hits.append(now)
            return None
