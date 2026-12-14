import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.constants import UserRole
from app.core.security import hash_password
from app.models.user import User
from app.repositories import user_repository
from app.schemas.common import RequestContext
from app.services import audit_service


def _email_conflict() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="A user with this email already exists",
    )


def _new_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
    role: UserRole,
    phone: str | None = None,
) -> User:
    email = email.strip().lower()
    if user_repository.get_by_email(db, email):
        raise _email_conflict()
    try:
        return user_repository.create(
            db,
            full_name=full_name.strip(),
            email=email,
            password_hash=hash_password(password),
            phone=phone,
            role=role,
        )
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "ix_users_email":
            db.rollback()
            raise _email_conflict() from None
        raise


def create_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
    role: UserRole,
    phone: str | None = None,
    ctx: RequestContext | None = None,
    created_by: uuid.UUID | None = None,
) -> User:
    if role == UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Use initial administrator setup")
    user = _new_user(db, full_name=full_name, email=email, password=password, role=role, phone=phone)
    if ctx is not None:
        audit_service.log_event(
            db,
            "auth.register" if created_by is None else "user.create",
            user_id=user.id if created_by is None else created_by,
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ctx.ip_address,
            user_agent=ctx.user_agent,
            details={"role": role.value} if created_by is not None else None,
        )
    db.commit()
    db.refresh(user)
    return user


def create_initial_admin(
    db: Session, *, full_name: str, email: str, password: str,
    ip_address: str | None = None, user_agent: str | None = None,
) -> User:
    user_repository.lock_admin_provisioning(db)
    if user_repository.administrator_count(db):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"code": "admin_setup_closed"})
    user = _new_user(db, full_name=full_name, email=email, password=password, role=UserRole.ADMIN)
    audit_service.log_event(db, "auth.admin_setup", user_id=user.id, ip_address=ip_address, user_agent=user_agent)
    db.commit()
    db.refresh(user)
    return user


def list_users(db: Session, limit: int, offset: int) -> list[User]:
    return user_repository.list_users(db, limit, offset)
