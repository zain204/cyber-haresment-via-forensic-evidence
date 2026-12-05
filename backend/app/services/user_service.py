from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.constants import UserRole
from app.core.security import hash_password
from app.models.user import User
from app.repositories import user_repository


def create_user(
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
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )
    user = user_repository.create(
        db,
        full_name=full_name.strip(),
        email=email,
        password_hash=hash_password(password),
        phone=phone,
        role=role,
    )
    db.commit()
    db.refresh(user)
    return user


def list_users(db: Session, limit: int, offset: int) -> list[User]:
    return user_repository.list_users(db, limit, offset)