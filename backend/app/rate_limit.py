"""Lightweight in-memory per-IP sliding-window rate limiter for expensive AI endpoints."""

from collections import defaultdict, deque
import time
from fastapi import HTTPException, Request

_REQUEST_LOG: dict[str, deque[float]] = defaultdict(deque)


def rate_limit(max_requests: int = 20, window_seconds: int = 60):
    """FastAPI dependency enforcing a bounded per-IP request rate."""

    def _dependency(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        key = f"{request.url.path}:{client_ip}"
        now = time.monotonic()
        bucket = _REQUEST_LOG[key]

        while bucket and now - bucket[0] > window_seconds:
            bucket.popleft()

        if len(bucket) >= max_requests:
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded ({max_requests} requests per {window_seconds}s). Please wait.",
            )
        bucket.append(now)

    return _dependency
