import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.login_attempt import LoginAttempt


def add(db: Session, **fields) -> AuditLog:
    log = AuditLog(**fields)
    db.add(log)
    db.flush()
    return log


def list_logs(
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
) -> tuple[list[AuditLog], int]:
    conditions = []
    if user_id is not None:
        conditions.append(AuditLog.user_id == user_id)
    if action:
        conditions.append(AuditLog.action == action)
    if action_prefix:
        conditions.append(AuditLog.action.startswith(action_prefix, autoescape=True))
    if resource_type:
        conditions.append(AuditLog.resource_type == resource_type)
    if resource_id:
        conditions.append(AuditLog.resource_id == resource_id)
    if created_from is not None:
        conditions.append(AuditLog.created_at >= created_from)
    if created_to is not None:
        conditions.append(AuditLog.created_at <= created_to)

    count_stmt = select(func.count()).select_from(AuditLog)
    rows_stmt = select(AuditLog)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
        rows_stmt = rows_stmt.where(*conditions)

    total = db.scalar(count_stmt) or 0
    rows_stmt = (
        rows_stmt.order_by(AuditLog.created_at.desc(), AuditLog.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(rows_stmt)), total


def list_actions(db: Session) -> list[str]:
    stmt = select(AuditLog.action).distinct().order_by(AuditLog.action)
    return list(db.scalars(stmt))


def count_user_events(db: Session, user_id: uuid.UUID, action: str, since: datetime) -> int:
    return db.scalar(select(func.count()).select_from(AuditLog).where(
        AuditLog.user_id == user_id, AuditLog.action == action, AuditLog.created_at >= since,
    )) or 0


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
) -> tuple[list[LoginAttempt], int]:
    conditions = []
    if email:
        conditions.append(LoginAttempt.email == email.strip().lower())
    if ip_address:
        conditions.append(LoginAttempt.ip_address == ip_address)
    if success is not None:
        conditions.append(LoginAttempt.success.is_(success))
    if created_from is not None:
        conditions.append(LoginAttempt.created_at >= created_from)
    if created_to is not None:
        conditions.append(LoginAttempt.created_at <= created_to)

    count_stmt = select(func.count()).select_from(LoginAttempt)
    rows_stmt = select(LoginAttempt)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
        rows_stmt = rows_stmt.where(*conditions)

    total = db.scalar(count_stmt) or 0
    rows_stmt = (
        rows_stmt.order_by(LoginAttempt.created_at.desc(), LoginAttempt.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(rows_stmt)), total


def count_failed_logins_since(db: Session, since: datetime) -> int:
    stmt = (
        select(func.count())
        .select_from(LoginAttempt)
        .where(LoginAttempt.success.is_(False), LoginAttempt.created_at >= since)
    )
    return db.scalar(stmt) or 0
