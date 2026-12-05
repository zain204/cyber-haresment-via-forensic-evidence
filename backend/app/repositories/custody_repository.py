import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.custody_entry import CustodyEntry


def add(db: Session, **fields) -> CustodyEntry:
    entry = CustodyEntry(**fields)
    db.add(entry)
    db.flush()
    return entry


def list_for_evidence(db: Session, evidence_id: uuid.UUID) -> list[CustodyEntry]:
    stmt = (
        select(CustodyEntry)
        .where(CustodyEntry.evidence_id == evidence_id)
        .order_by(CustodyEntry.created_at)
    )
    return list(db.scalars(stmt))