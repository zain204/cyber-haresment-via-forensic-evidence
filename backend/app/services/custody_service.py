import uuid

from sqlalchemy.orm import Session

from app.core.constants import CustodyAction
from app.models.custody_entry import CustodyEntry
from app.repositories import custody_repository


def record(
    db: Session,
    *,
    evidence_id: uuid.UUID,
    performed_by: uuid.UUID | None,
    action: CustodyAction,
    description: str | None = None,
    ip_address: str | None = None,
) -> CustodyEntry:
    """Append a chain-of-custody entry. The caller commits."""
    return custody_repository.add(
        db,
        evidence_id=evidence_id,
        performed_by=performed_by,
        action=action,
        description=description,
        ip_address=ip_address,
    )


def list_for_evidence(db: Session, evidence_id: uuid.UUID) -> list[CustodyEntry]:
    return custody_repository.list_for_evidence(db, evidence_id)