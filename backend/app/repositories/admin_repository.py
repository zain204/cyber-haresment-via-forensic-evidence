import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.refresh_token import RefreshToken


def count_by(db: Session, column) -> dict[str, int]:
    """Count rows grouped by a column. Enum keys are returned as their values."""
    rows = db.execute(select(column, func.count()).group_by(column)).all()
    return {
        (key.value if hasattr(key, "value") else str(key)): count for key, count in rows
    }


def count_where(db: Session, model, *conditions) -> int:
    stmt = select(func.count()).select_from(model)
    if conditions:
        stmt = stmt.where(*conditions)
    return db.scalar(stmt) or 0


def revoke_user_tokens(db: Session, user_id: uuid.UUID) -> int:
    """Revoke all active refresh tokens of a user. Returns how many were revoked."""
    result = db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked.is_(False))
        .values(revoked=True)
    )
    return result.rowcount or 0