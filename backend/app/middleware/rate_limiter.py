import logging
import math
import threading
import time
from collections import deque

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.config import settings

logger = logging.getLogger("app.security")

WINDOW_SECONDS = 60
CLEANUP_INTERVAL_SECONDS = 60
STALE_AFTER_SECONDS = 2 * WINDOW_SECONDS
API_PREFIX = "/api/"


class SlidingWindowLimiter:
    """Counts requests per key in a sliding window. Kept in memory (single process)."""

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = {}
        self._lock = threading.Lock()
        self._last_cleanup = time.monotonic()

    def check(
        self, key: tuple[str, str], limit: int, window: int = WINDOW_SECONDS
    ) -> tuple[bool, int]:
        """Return (allowed, seconds until the next request would be allowed)."""
        now = time.monotonic()
        with self._lock:
            self._cleanup(now)
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - window:
                hits.popleft()
            if len(hits) >= limit:
                return False, max(1, math.ceil(hits[0] + window - now))
            hits.append(now)
            return True, 0

    def _cleanup(self, now: float) -> None:
        """Drop keys that have been idle, so memory does not grow forever."""
        if now - self._last_cleanup < CLEANUP_INTERVAL_SECONDS:
            return
        self._last_cleanup = now
        stale = [
            key
            for key, hits in self._hits.items()
            if not hits or hits[-1] <= now - STALE_AFTER_SECONDS
        ]
        for key in stale:
            del self._hits[key]


def _rule_for(path: str) -> tuple[str, int]:
    if path == "/api/v1/auth/login":
        return "login", settings.RATE_LIMIT_LOGIN_PER_MINUTE
    if path == "/api/v1/auth/register":
        return "register", settings.RATE_LIMIT_REGISTER_PER_MINUTE
    return "default", settings.RATE_LIMIT_PER_MINUTE


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, limiter: SlidingWindowLimiter | None = None) -> None:
        super().__init__(app)
        self.limiter = limiter or SlidingWindowLimiter()

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if (
            not settings.RATE_LIMIT_ENABLED
            or not path.startswith(API_PREFIX)
            or request.method == "OPTIONS"
        ):
            return await call_next(request)

        path = path.rstrip("/")
        group, limit = _rule_for(path)
        if path == "/api/v1/auth/admin-setup" and request.method == "POST":
            group, limit = "admin-setup", settings.RATE_LIMIT_REGISTER_PER_MINUTE
        client_ip = request.client.host if request.client else "unknown"

        allowed, retry_after = self.limiter.check((client_ip, group), limit)
        if not allowed:
            logger.warning(
                "Rate limit exceeded: group=%s request_id=%s",
                group,
                getattr(request.state, "request_id", None),
            )
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please try again later."},
                headers={"Retry-After": str(retry_after)},
            )
        return await call_next(request)
