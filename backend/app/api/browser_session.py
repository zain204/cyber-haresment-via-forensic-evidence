from datetime import datetime, timezone
from urllib.parse import urlsplit

from fastapi import HTTPException, Request, Response

from app.core.config import settings
from app.schemas.auth import AccessTokenResponse, TokenResponse

BROWSER_HEADER = "X-CHFS-Session"
REFRESH_COOKIE = "__Host-chfs-refresh"


def is_browser_session(request: Request) -> bool:
    mode = request.headers.get(BROWSER_HEADER)
    if mode is None:
        return False

    origin = request.headers.get("Origin", "")
    allowed = settings.AUTH_BROWSER_ORIGINS or (
        ["http://localhost:5173"] if settings.DEBUG else []
    )
    if mode == "browser" and origin in allowed:
        parsed = urlsplit(origin)
        if parsed.scheme == "https" or (
            settings.DEBUG and parsed.hostname == "localhost" and parsed.scheme == "http"
        ):
            return True

    raise HTTPException(status_code=403, detail="Browser session request is not allowed")


def browser_refresh_token(request: Request) -> str | None:
    token = request.cookies.get(REFRESH_COOKIE)
    return token if token and len(token) <= 256 else None


def set_browser_session(response: Response, tokens: TokenResponse) -> AccessTokenResponse:
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh_token,
        max_age=max(0, int((tokens.refresh_expires_at - datetime.now(timezone.utc)).total_seconds())),
        path="/",
        secure=True,
        httponly=True,
        samesite="strict",
    )
    return AccessTokenResponse(access_token=tokens.access_token, expires_in=tokens.expires_in)


def clear_browser_session(response: Response) -> None:
    response.delete_cookie(
        REFRESH_COOKIE, path="/", secure=True, httponly=True, samesite="strict"
    )
