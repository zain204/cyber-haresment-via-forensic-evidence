import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(
    subject: str, role: str, *, session_id: uuid.UUID | None = None
) -> tuple[str, int]:
    """Return (token, lifetime in seconds)."""
    lifetime = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + lifetime,
    }
    if session_id is not None:
        payload["sid"] = str(session_id)
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return token, int(lifetime.total_seconds())


def decode_access_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


def _sign_refresh_payload(payload: str) -> str:
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        f"refresh-session:{payload}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def generate_refresh_token(*, session_id: uuid.UUID | None = None) -> str:
    nonce = secrets.token_urlsafe(48)
    if session_id is None:
        return nonce
    payload = f"{session_id.hex}.{nonce}"
    return f"{payload}.{_sign_refresh_payload(payload)}"


def refresh_session_id(token: str) -> uuid.UUID | None:
    """Authenticate the session reference before using it for replay detection."""
    payload, separator, signature = token.rpartition(".")
    if not separator or len(signature) != 64 or not signature.isascii():
        return None
    if not hmac.compare_digest(_sign_refresh_payload(payload), signature):
        return None
    try:
        return uuid.UUID(hex=payload.split(".", 1)[0])
    except ValueError:
        return None


def hash_token(token: str) -> str:
    """Refresh tokens are stored hashed, never in plain text."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
