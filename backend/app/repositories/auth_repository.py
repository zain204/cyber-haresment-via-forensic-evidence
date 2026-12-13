import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.login_attempt import LoginAttempt
from app.models.refresh_token import RefreshToken


def add_login_attempt(
    db: Session,
    *,
    email: str,
    user_id: uuid.UUID | None,
    ip_address: str | None,
    user_agent: str | None,
    success: bool,
) -> LoginAttempt:
    attempt = LoginAttempt(
        email=email,
        user_id=user_id,
        ip_address=ip_address,
        user_agent=user_agent,
        success=success,
    )
    db.add(attempt)
    db.flush()
    return attempt


def count_failures_since(db: Session, email: str, since: datetime) -> int:
    stmt = (
        select(func.count())
        .select_from(LoginAttempt)
        .where(
            LoginAttempt.email == email,
            LoginAttempt.success.is_(False),
            LoginAttempt.created_at >= since,
        )
    )
    return db.scalar(stmt) or 0


def last_success_time(db: Session, email: str) -> datetime | None:
    stmt = select(func.max(LoginAttempt.created_at)).where(
        LoginAttempt.email == email, LoginAttempt.success.is_(True)
    )
    return db.scalar(stmt)


def add_refresh_token(
    db: Session,
    *,
    session_id: uuid.UUID,
    user_id: uuid.UUID,
    token_hash: str,
    expires_at: datetime,
) -> RefreshToken:
    record = RefreshToken(
        id=session_id, user_id=user_id, token_hash=token_hash, expires_at=expires_at
    )
    db.add(record)
    db.flush()
    return record


def lock_refresh_session(
    db: Session, token_hash: str, session_id: uuid.UUID | None
) -> RefreshToken | None:
    # Older opaque tokens only have a stored hash to look up.
    identity = (
        RefreshToken.id == session_id if session_id is not None
        else RefreshToken.token_hash == token_hash
    )
    return db.scalar(select(RefreshToken).where(identity).with_for_update())


def is_session_active(
    db: Session, session_id: uuid.UUID, user_id: uuid.UUID, now: datetime
) -> bool:
    stmt = select(RefreshToken.id).where(
        RefreshToken.id == session_id,
        RefreshToken.user_id == user_id,
        RefreshToken.revoked.is_(False),
        RefreshToken.expires_at > now,
    )
    return db.scalar(stmt) is not None


def active_session_count(db: Session, user_id: uuid.UUID, now: datetime) -> int:
    return db.scalar(select(func.count()).select_from(RefreshToken).where(
        RefreshToken.user_id == user_id,
        RefreshToken.revoked.is_(False),
        RefreshToken.expires_at > now,
    )) or 0
