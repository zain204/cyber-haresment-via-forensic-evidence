import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.analysis_result import AnalysisResult
from app.models.analysis_review import AnalysisReview
from app.models.blockchain_record import BlockchainRecord
from app.models.case import Case
from app.models.evidence import Evidence
from app.models.report import Report
from app.models.user import User
from app.repositories import admin_repository, audit_repository, user_repository
from app.schemas.admin import StatsOut, UserAdminUpdate
from app.schemas.audit import (
    AuditLogOut,
    AuditLogPage,
    LoginAttemptOut,
    LoginAttemptPage,
)
from app.schemas.common import RequestContext
from app.services import audit_service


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
    user = user_repository.get_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.id == admin.id:
        # This also guarantees that at least one active admin always remains
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own account here",
        )

    changes: dict[str, list] = {}
    if data.role is not None and data.role != user.role:
        changes["role"] = [user.role.value, data.role.value]
        user.role = data.role
    if data.is_active is not None and data.is_active != user.is_active:
        changes["is_active"] = [user.is_active, data.is_active]
        user.is_active = data.is_active
        if not data.is_active:
            # The user cannot start new sessions; existing access tokens stop working
            # immediately because every request checks is_active.
            changes["revoked_refresh_tokens"] = [
                admin_repository.revoke_user_tokens(db, user.id)
            ]

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Nothing to change"
        )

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