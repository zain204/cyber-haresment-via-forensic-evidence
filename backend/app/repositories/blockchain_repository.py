import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import LedgerEventType
from app.models.blockchain_record import BlockchainRecord


def add(db: Session, **fields) -> BlockchainRecord:
    record = BlockchainRecord(**fields)
    db.add(record)
    db.flush()
    return record


def get_last_record(db: Session) -> BlockchainRecord | None:
    stmt = select(BlockchainRecord).order_by(BlockchainRecord.created_at.desc()).limit(1)
    return db.scalar(stmt)


def get_upload_record(db: Session, evidence_id: uuid.UUID) -> BlockchainRecord | None:
    stmt = (
        select(BlockchainRecord)
        .where(
            BlockchainRecord.evidence_id == evidence_id,
            BlockchainRecord.event_type == LedgerEventType.UPLOADED,
        )
        .order_by(BlockchainRecord.created_at)
        .limit(1)
    )
    return db.scalar(stmt)


def get_report_record(db: Session, report_id: uuid.UUID) -> BlockchainRecord | None:
    stmt = (
        select(BlockchainRecord)
        .where(
            BlockchainRecord.report_id == report_id,
            BlockchainRecord.event_type == LedgerEventType.REPORT_GENERATED,
        )
        .order_by(BlockchainRecord.created_at)
        .limit(1)
    )
    return db.scalar(stmt)


def list_for_evidence(db: Session, evidence_id: uuid.UUID) -> list[BlockchainRecord]:
    stmt = (
        select(BlockchainRecord)
        .where(BlockchainRecord.evidence_id == evidence_id)
        .order_by(BlockchainRecord.created_at)
    )
    return list(db.scalars(stmt))


def list_all(db: Session) -> list[BlockchainRecord]:
    return list(db.scalars(select(BlockchainRecord).order_by(BlockchainRecord.created_at)))