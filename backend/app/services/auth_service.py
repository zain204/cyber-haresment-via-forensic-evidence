import hmac
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import UserRole
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    refresh_session_id,
    verify_password,
)
from app.models.user import User
from app.repositories import auth_repository, user_repository
from app.schemas.auth import AdminSetupAvailability, AdminSetupRequest, RegisterRequest, TokenResponse
from app.services import audit_service, user_service

# Used to keep response time similar when the email does not exist
DUMMY_HASH = hash_password("not-a-real-password-1")


def _invalid_credentials() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid email or password",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _invalid_refresh_token() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
    )


def _is_locked(db: Session, email: str) -> bool:
    now = datetime.now(timezone.utc)
    since = now - timedelta(minutes=settings.LOCKOUT_MINUTES)
    last_success = auth_repository.last_success_time(db, email)
    if last_success and last_success > since:
        since = last_success
    failures = auth_repository.count_failures_since(db, email, since)
    return failures >= settings.MAX_FAILED_LOGINS


def _token_response(
    user: User, session_id: uuid.UUID, refresh_token: str, refresh_expires_at: datetime
) -> TokenResponse:
    access_token, expires_in = create_access_token(
        str(user.id), user.role.value, session_id=session_id
    )
    return TokenResponse(
        access_token=access_token, refresh_token=refresh_token, expires_in=expires_in,
        refresh_expires_at=refresh_expires_at,
    )


def _issue_tokens(db: Session, user: User) -> TokenResponse:
    session_id = uuid.uuid4()
    refresh_token = generate_refresh_token(session_id=session_id)
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    auth_repository.add_refresh_token(
        db,
        session_id=session_id,
        user_id=user.id,
        token_hash=hash_token(refresh_token),
        expires_at=expires_at,
    )
    return _token_response(user, session_id, refresh_token, expires_at)


def register(
    db: Session, data: RegisterRequest, ip_address: str | None, user_agent: str | None
) -> User:
    # Public registration always creates a complainant
    user = user_service.create_user(
        db,
        full_name=data.full_name,
        email=data.email,
        password=data.password,
        phone=data.phone,
        role=UserRole.COMPLAINANT,
    )
    audit_service.log_event(
        db,
        "auth.register",
        user_id=user.id,
        resource_type="user",
        resource_id=str(user.id),
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return user


def admin_setup_availability(db: Session) -> AdminSetupAvailability:
    if user_repository.administrator_count(db):
        return AdminSetupAvailability(state="closed")
    return AdminSetupAvailability(state="available" if settings.ADMIN_SETUP_KEY else "unconfigured")


def register_admin(db: Session, data: AdminSetupRequest, ip_address: str | None, user_agent: str | None) -> None:
    configured = settings.ADMIN_SETUP_KEY
    if configured is None or not hmac.compare_digest(
        configured.get_secret_value().encode(), data.setup_key.get_secret_value().encode()
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator setup was not authorized")
    user_service.create_initial_admin(
        db, full_name=data.full_name, email=str(data.email), password=data.password.get_secret_value(),
        ip_address=ip_address, user_agent=user_agent,
    )


def login(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None,
    user_agent: str | None,
    previous_browser_token: str | None = None,
    expected_role: UserRole | None = None,
) -> TokenResponse:
    email = email.strip().lower()

    if _is_locked(db, email):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please try again later.",
        )

    user = user_repository.get_by_email(db, email)
    checked_hash = user.password_hash if user else DUMMY_HASH
    password_ok = verify_password(password, checked_hash)

    if user is None or not password_ok:
        auth_repository.add_login_attempt(
            db,
            email=email,
            user_id=user.id if user else None,
            ip_address=ip_address,
            user_agent=user_agent,
            success=False,
        )
        audit_service.log_event(
            db,
            "auth.login_failed",
            user_id=user.id if user else None,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise _invalid_credentials()

    # Serialize session creation with role changes and deactivation on this account.
    user = user_repository.lock_by_id(db, user.id)
    if user is None or user.email != email or user.password_hash != checked_hash:
        raise _invalid_credentials()
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="This account is disabled"
        )
    if expected_role is not None and user.role != expected_role:
        raise _invalid_credentials()
    if user.role == UserRole.ADMIN:
        if user_repository.administrator_count(db) != 1:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Administrator access requires operator review")
        if auth_repository.active_session_count(db, user.id, datetime.now(timezone.utc)):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"code": "admin_session_active"})

    auth_repository.add_login_attempt(
        db,
        email=email,
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
        success=True,
    )
    user.last_login_at = datetime.now(timezone.utc)
    if previous_browser_token is not None:
        previous = auth_repository.lock_refresh_session(
            db, hash_token(previous_browser_token), refresh_session_id(previous_browser_token)
        )
        if previous is not None:
            previous.revoked = True
    tokens = _issue_tokens(db, user)
    audit_service.log_event(
        db,
        "auth.login",
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return tokens


def refresh(
    db: Session, refresh_token: str, ip_address: str | None, user_agent: str | None
) -> TokenResponse:
    token_hash = hash_token(refresh_token)
    record = auth_repository.lock_refresh_session(
        db, token_hash, refresh_session_id(refresh_token)
    )
    now = datetime.now(timezone.utc)
    if record is None or record.revoked or record.expires_at <= now:
        raise _invalid_refresh_token()

    if not hmac.compare_digest(record.token_hash, token_hash):
        # A signed, previously rotated token signals reuse of this session.
        record.revoked = True
        audit_service.log_event(
            db, "auth.token_replay", user_id=record.user_id,
            ip_address=ip_address, user_agent=user_agent,
        )
        db.commit()
        raise _invalid_refresh_token()

    user = user_repository.get_by_id(db, record.user_id)
    if user is None or not user.is_active:
        raise _invalid_refresh_token()
    if user.role == UserRole.ADMIN and (
        user_repository.administrator_count(db) != 1 or auth_repository.active_session_count(db, user.id, now) != 1
    ):
        raise _invalid_refresh_token()

    # Rotate under the row lock without extending the absolute session lifetime.
    replacement = generate_refresh_token(session_id=record.id)
    record.token_hash = hash_token(replacement)
    tokens = _token_response(user, record.id, replacement, record.expires_at)
    audit_service.log_event(
        db,
        "auth.token_refresh",
        user_id=user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    return tokens


def logout(
    db: Session, refresh_token: str, ip_address: str | None, user_agent: str | None
) -> None:
    record = auth_repository.lock_refresh_session(
        db, hash_token(refresh_token), refresh_session_id(refresh_token)
    )
    if record is not None and not record.revoked:
        record.revoked = True
        audit_service.log_event(
            db,
            "auth.logout",
            user_id=record.user_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
