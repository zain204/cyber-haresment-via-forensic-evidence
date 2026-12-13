import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import UserRole
from app.core.security import hash_password, verify_password
from app.models.analysis_result import AnalysisResult
from app.models.analysis_review import AnalysisReview
from app.models.blockchain_record import BlockchainRecord
from app.models.case import Case
from app.models.evidence import Evidence
from app.models.report import Report
from app.models.user import User
from app.repositories import admin_repository, audit_repository, auth_repository, user_repository
from app.schemas.admin import AdminProfileResult, AdminProfileUpdate, StatsOut, UserAdminUpdate
from app.schemas.audit import (
    AuditLogOut,
    AuditLogPage,
    LoginAttemptOut,
    LoginAttemptPage,
)
from app.schemas.common import RequestContext
from app.schemas.user import UserOut
from app.services import audit_service

PROFILE_VERIFICATION_FAILED = "auth.admin_profile_verification_failed"


def update_own_profile(
    db: Session, user_id: uuid.UUID, session_id: uuid.UUID,
    data: AdminProfileUpdate, request_id: str,
) -> AdminProfileResult:
    admin = user_repository.lock_by_id(db, user_id)
    now = datetime.now(timezone.utc)
    if (
        admin is None or not admin.is_active or admin.role != UserRole.ADMIN
        or user_repository.administrator_count(db) != 1
        or not auth_repository.is_session_active(db, session_id, user_id, now)
        or auth_repository.active_session_count(db, user_id, now) != 1
    ):
        raise HTTPException(status_code=401, detail="Administrator session is no longer active")

    email = str(data.email).lower() if data.email is not None else admin.email
    name_changed = data.full_name is not None and data.full_name != admin.full_name
    email_changed = email != admin.email
    credentials_changed = email_changed or data.new_password is not None
    if not name_changed and not credentials_changed:
        raise HTTPException(status_code=400, detail="No profile changes were supplied")

    if credentials_changed:
        since = now - timedelta(minutes=settings.LOCKOUT_MINUTES)
        if audit_repository.count_user_events(db, user_id, PROFILE_VERIFICATION_FAILED, since) >= settings.MAX_FAILED_LOGINS:
            raise HTTPException(status_code=429, detail={"code": "verification_limited"})
        if data.current_password is None:
            raise HTTPException(status_code=422, detail={"code": "current_password_required"})
        if not verify_password(data.current_password.get_secret_value(), admin.password_hash):
            audit_service.log_event(db, PROFILE_VERIFICATION_FAILED, user_id=user_id, details={"request_id": request_id})
            db.commit()
            raise HTTPException(status_code=403, detail={"code": "current_password_incorrect"})
        if data.new_password == data.current_password:
            raise HTTPException(status_code=422, detail={"code": "password_unchanged"})
        if email_changed and user_repository.get_by_email(db, email) is not None:
            raise HTTPException(status_code=409, detail={"code": "email_unavailable"})

    if data.new_password is not None:
        admin.password_hash = hash_password(data.new_password.get_secret_value())
    if name_changed:
        admin.full_name = data.full_name
    admin.email = email
    try:
        if credentials_changed:
            admin_repository.revoke_user_tokens(db, user_id)
        audit_service.log_event(db, "auth.admin_profile_updated", user_id=user_id, details={
            "request_id": request_id,
            "name_changed": name_changed,
            "email_changed": email_changed,
            "password_changed": data.new_password is not None,
        })
        result = AdminProfileResult(
            reauthentication_required=credentials_changed,
            user=None if credentials_changed else UserOut.model_validate(admin),
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "ix_users_email":
            raise HTTPException(status_code=409, detail={"code": "email_unavailable"}) from None
        raise
    return result


def get_stats(db: Session) -> StatsOut:
    now = datetime.now(timezone.utc)
    active = admin_repository.count_where(db, User, User.is_active.is_(True))
    inactive = admin_repository.count_where(db, User, User.is_active.is_(False))

    return StatsOut(
        generated_at=now,
        users_by_role=admin_repository.count_by(db, User.role),
        users_active=active,
        users_inactive=inactive,
        cases_by_status=admin_repository.count_by(db, Case.status),
        cases_by_priority=admin_repository.count_by(db, Case.priority),
        evidence_total=admin_repository.count_where(db, Evidence),
        evidence_by_type=admin_repository.count_by(db, Evidence.evidence_type),
        evidence_by_platform=admin_repository.count_by(db, Evidence.source_platform),
        evidence_by_integrity=admin_repository.count_by(db, Evidence.integrity_status),
        analysis_by_category=admin_repository.count_by(db, AnalysisResult.category),
        analysis_by_severity=admin_repository.count_by(db, AnalysisResult.severity),
        reviews_by_decision=admin_repository.count_by(db, AnalysisReview.decision),
        reports_total=admin_repository.count_where(db, Report),
        ledger_records=admin_repository.count_where(db, BlockchainRecord),
        failed_logins_last_24h=audit_repository.count_failed_logins_since(
            db, now - timedelta(hours=24)
        ),
    )


def update_user(
    db: Session,
    user_id: uuid.UUID,
    data: UserAdminUpdate,
    admin: User,
    ctx: RequestContext,
) -> User:
    user = user_repository.lock_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.id == admin.id:
        # This also guarantees that at least one active admin always remains
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own account here",
        )
    if user.role == UserRole.ADMIN or data.role == UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The administrator role is reserved for initial setup")

    changes: dict[str, list] = {}
    if data.role is not None and data.role != user.role:
        changes["role"] = [user.role.value, data.role.value]
        user.role = data.role
    if data.is_active is not None and data.is_active != user.is_active:
        changes["is_active"] = [user.is_active, data.is_active]
        user.is_active = data.is_active

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Nothing to change"
        )

    if "role" in changes or ("is_active" in changes and not user.is_active):
        changes["revoked_refresh_tokens"] = [admin_repository.revoke_user_tokens(db, user.id)]

    audit_service.log_event(
        db,
        "admin.user_update",
        user_id=admin.id,
        resource_type="user",
        resource_id=str(user.id),
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
        details={"changes": changes},
    )
    db.commit()
    db.refresh(user)
    return user


def list_audit_logs(
    db: Session,
    *,
    user_id: uuid.UUID | None,
    action: str | None,
    action_prefix: str | None,
    resource_type: str | None,
    resource_id: str | None,
    created_from: datetime | None,
    created_to: datetime | None,
    limit: int,
    offset: int,
) -> AuditLogPage:
    rows, total = audit_repository.list_logs(
        db,
        user_id=user_id,
        action=action,
        action_prefix=action_prefix,
        resource_type=resource_type,
        resource_id=resource_id,
        created_from=created_from,
        created_to=created_to,
        limit=limit,
        offset=offset,
    )
    return AuditLogPage(
        total=total,
        limit=limit,
        offset=offset,
        items=[AuditLogOut.model_validate(row) for row in rows],
    )


def list_audit_actions(db: Session) -> list[str]:
    return audit_repository.list_actions(db)


def list_login_attempts(
    db: Session,
    *,
    email: str | None,
    ip_address: str | None,
    success: bool | None,
    created_from: datetime | None,
    created_to: datetime | None,
    limit: int,
    offset: int,
) -> LoginAttemptPage:
    rows, total = audit_repository.list_login_attempts(
        db,
        email=email,
        ip_address=ip_address,
        success=success,
        created_from=created_from,
        created_to=created_to,
        limit=limit,
        offset=offset,
    )
    return LoginAttemptPage(
        total=total,
        limit=limit,
        offset=offset,
        items=[LoginAttemptOut.model_validate(row) for row in rows],
    )
