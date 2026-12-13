import logging
import re
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger("app.access")

_UNSAFE_CHARS = re.compile(r"[^\x20-\x7e]")
MAX_LOGGED_CHARS = 200


def safe_text(value: str, limit: int = MAX_LOGGED_CHARS) -> str:
    """Remove control characters so a request cannot forge extra log lines."""
    return _UNSAFE_CHARS.sub("?", value)[:limit]


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log route templates and correlation IDs without request or client values."""

    async def dispatch(self, request: Request, call_next):
        # Always generate our own ID: a client-supplied one could be used to forge logs
        request_id = uuid.uuid4().hex
        request.state.request_id = request_id

        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - started) * 1000

        response.headers["X-Request-ID"] = request_id

        if response.status_code >= 500:
            level = logging.ERROR
        elif response.status_code >= 400:
            level = logging.WARNING
        else:
            level = logging.INFO
        route_template = getattr(request.scope.get("route"), "path", "<unmatched>")
        logger.log(
            level,
            "%s %s %s %s %.1fms",
            request_id,
            safe_text(request.method, 10),
            safe_text(route_template),
            response.status_code,
            duration_ms,
        )
        return response
