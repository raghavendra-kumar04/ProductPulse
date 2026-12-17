"""Simple thread-safe TTL cache for dashboard and emerging radar analytics."""

import threading
import time
from typing import Any, Optional

_LOCK = threading.Lock()
_STORE: dict[str, tuple[float, Any]] = {}


def cache_get(key: str) -> Optional[Any]:
    """Return cached value if present and not expired."""
    with _LOCK:
        entry = _STORE.get(key)
        if not entry:
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            _STORE.pop(key, None)
            return None
        return value


def cache_set(key: str, value: Any, ttl_seconds: int = 60) -> None:
    """Store value in cache with TTL."""
    with _LOCK:
        _STORE[key] = (time.monotonic() + ttl_seconds, value)


def invalidate_analytics_cache() -> None:
    """Clear all cached analytics entries after data mutations."""
    with _LOCK:
        _STORE.clear()
