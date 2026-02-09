from __future__ import annotations

import threading
import time
from dataclasses import dataclass


@dataclass
class RateLimitResult:
    allowed: bool
    retry_after_s: int
    remaining: int


class FixedWindowRateLimiter:
    """
    Simple fixed-window rate limiter keyed by a string (e.g., IP).
    """

    def __init__(self, *, limit: int, window_s: int, time_fn=time.time):
        self.limit = limit
        self.window_s = window_s
        self._time = time_fn
        self._lock = threading.Lock()
        self._windows: dict[str, tuple[int, float]] = {}
        # key -> (count, window_start_ts)

    def check(self, key: str) -> RateLimitResult:
        now = self._time()
        with self._lock:
            count, start = self._windows.get(key, (0, now))
            if now - start >= self.window_s:
                count, start = 0, now

            if count >= self.limit:
                retry_after = max(1, int(self.window_s - (now - start)))
                return RateLimitResult(allowed=False, retry_after_s=retry_after, remaining=0)

            count += 1
            self._windows[key] = (count, start)
            remaining = max(0, self.limit - count)
            return RateLimitResult(allowed=True, retry_after_s=0, remaining=remaining)


