import hashlib
import uuid

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.evidence import Evidence

EVIDENCE_HASH_LOCK_NAMESPACE = 470621532


def lock_case_hash(db: Session, case_id: uuid.UUID, sha256_hash: str) -> None:
    """Serialize submissions of the same bytes to the same case until commit."""
    key = hashlib.sha256(f"{case_id}:{sha256_hash}".encode("ascii")).digest()
    db.execute(
        text("SELECT pg_advisory_xact_lock(:namespace, :key)"),
        {"namespace": EVIDENCE_HASH_LOCK_NAMESPACE, "key": int.from_bytes(key[:4], "big", signed=True)},
    )


def get_by_id(db: Session, evidence_id: uuid.UUID) -> Evidence | None:
    return db.get(Evidence, evidence_id)


def get_by_number(db: Session, evidence_number: str) -> Evidence | None:
    return db.scalar(select(Evidence).where(Evidence.evidence_number == evidence_number))


def get_by_hash_in_case(db: Session, case_id: uuid.UUID, sha256_hash: str) -> Evidence | None:
    return db.scalar(
        select(Evidence).where(
            Evidence.case_id == case_id, Evidence.sha256_hash == sha256_hash
        )
    )


def create(db: Session, **fields) -> Evidence:
    evidence = Evidence(**fields)
    db.add(evidence)
    db.flush()
    return evidence


def list_for_case(db: Session, case_id: uuid.UUID) -> list[Evidence]:
    stmt = (
        select(Evidence)
        .where(Evidence.case_id == case_id)
        .order_by(Evidence.created_at.desc())
    )
    return list(db.scalars(stmt))
