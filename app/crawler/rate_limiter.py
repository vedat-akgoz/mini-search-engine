from __future__ import annotations

import threading
import time


class RateLimiter:
    """
    Simple thread-safe rate limiter.

    Ensures the overall request rate does not exceed `rate_per_sec`
    across all worker threads sharing this limiter.
    """

    def __init__(self, rate_per_sec: float) -> None:
        if rate_per_sec <= 0:
            raise ValueError("rate_per_sec must be greater than 0")

        self._rate_per_sec = rate_per_sec
        self._min_interval = 1.0 / rate_per_sec
        self._lock = threading.Lock()
        self._next_allowed_time = time.monotonic()

    @property
    def rate_per_sec(self) -> float:
        return self._rate_per_sec

    def acquire(self) -> float:
        """
        Block until the caller is allowed to proceed.

        Returns the sleep duration actually waited (0 if no wait was needed).
        """
        waited = 0.0

        with self._lock:
            now = time.monotonic()

            if now < self._next_allowed_time:
                waited = self._next_allowed_time - now
                time.sleep(waited)
                now = time.monotonic()

            self._next_allowed_time = max(now, self._next_allowed_time) + self._min_interval

        return waited