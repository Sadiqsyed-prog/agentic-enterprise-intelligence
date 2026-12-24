"""Thread-safe in-memory sliding-window rate limiter."""

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    """Simple per-key sliding-window rate limiter for auth and query endpoints."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, max_requests: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please wait briefly before retrying.",
                )
            bucket.append(now)

    def reset(self) -> None:
        """Reset counters (useful in automated tests)."""
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


def client_rate_key(request: Request, scope: str) -> str:
    """Derive a stable per-client rate key without storing sensitive headers."""
    client_ip = request.client.host if request.client else "unknown"
    return f"{scope}:{client_ip}"
