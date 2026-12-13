import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.constants import UserRole
from app.models.user import User


def lock_admin_provisioning(db: Session) -> None:
    db.execute(select(func.pg_advisory_xact_lock(0x43484653, 1)))


def administrator_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(User).where(User.role == UserRole.ADMIN)) or 0


def administrators(db: Session) -> list[User]:
    return list(db.scalars(select(User).where(User.role == UserRole.ADMIN).limit(2)))


def get_by_id(db: Session, user_id: uuid.UUID) -> User | None:
    return db.get(User, user_id)


def lock_by_id(db: Session, user_id: uuid.UUID) -> User | None:
    return db.scalar(
        select(User).where(User.id == user_id).with_for_update(key_share=True).execution_options(populate_existing=True)
    )


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))


def create(db: Session, **fields) -> User:
    user = User(**fields)
    db.add(user)
    db.flush()
    return user


def list_users(db: Session, limit: int, offset: int) -> list[User]:
    stmt = select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)
    return list(db.scalars(stmt))
