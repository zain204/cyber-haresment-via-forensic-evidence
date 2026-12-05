from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def add(db: Session, **fields) -> AuditLog:
    log = AuditLog(**fields)
    db.add(log)
    db.flush()
    return log