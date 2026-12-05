import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.blockchain.base import ChainVerification, LedgerAdapter, LedgerEntry
from app.core.constants import LedgerEventType, LedgerType
from app.models.blockchain_record import BlockchainRecord
from app.repositories import blockchain_repository

# Arbitrary constant used for the PostgreSQL advisory lock
LEDGER_LOCK_KEY = 872301145


def compute_record_hash(
    *,
    previous_hash: str | None,
    event_type: LedgerEventType,
    anonymized_case_id: str,
    data_hash: str,
    evidence_id: uuid.UUID | None,
    report_id: uuid.UUID | None,
    custody_entry_id: uuid.UUID | None,
    created_at: datetime,
) -> str:
    """Deterministic SHA-256 over the canonical form of a ledger record."""
    payload = {
        "previous_hash": previous_hash,
        "event_type": event_type.value,
        "anonymized_case_id": anonymized_case_id,
        "data_hash": data_hash,
        "evidence_id": str(evidence_id) if evidence_id else None,
        "report_id": str(report_id) if report_id else None,
        "custody_entry_id": str(custody_entry_id) if custody_entry_id else None,
        "created_at": created_at.astimezone(timezone.utc).isoformat(),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class LocalLedgerAdapter(LedgerAdapter):
    """Tamper-evident hash chain stored in the blockchain_records table."""

    ledger_type = LedgerType.LOCAL

    def append(self, db: Session, entry: LedgerEntry) -> BlockchainRecord:
        # One writer at a time, otherwise two records could share the same previous hash.
        # The lock is released automatically when the transaction ends.
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": LEDGER_LOCK_KEY})

        head = blockchain_repository.get_last_record(db)
        previous_hash = head.record_hash if head else None
        created_at = datetime.now(timezone.utc)

        record_hash = compute_record_hash(
            previous_hash=previous_hash,
            event_type=entry.event_type,
            anonymized_case_id=entry.anonymized_case_id,
            data_hash=entry.data_hash,
            evidence_id=entry.evidence_id,
            report_id=entry.report_id,
            custody_entry_id=entry.custody_entry_id,
            created_at=created_at,
        )
        return blockchain_repository.add(
            db,
            evidence_id=entry.evidence_id,
            report_id=entry.report_id,
            custody_entry_id=entry.custody_entry_id,
            event_type=entry.event_type,
            ledger_type=self.ledger_type,
            anonymized_case_id=entry.anonymized_case_id,
            data_hash=entry.data_hash,
            previous_hash=previous_hash,
            record_hash=record_hash,
            created_at=created_at,
        )

    def verify_chain(self, db: Session) -> ChainVerification:
        records = blockchain_repository.list_all(db)
        total = len(records)
        if total == 0:
            return ChainVerification(True, 0, 0, None, None, None)

        by_previous: dict[str | None, list[BlockchainRecord]] = {}
        for record in records:
            by_previous.setdefault(record.previous_hash, []).append(record)

        first_records = by_previous.get(None, [])
        if len(first_records) != 1:
            reason = (
                "The ledger has more than one first record"
                if first_records
                else "The first record of the ledger is missing"
            )
            return ChainVerification(False, total, 0, None, None, reason)

        current: BlockchainRecord | None = first_records[0]
        verified = 0
        head_hash: str | None = None

        while current is not None and verified <= total:
            expected = compute_record_hash(
                previous_hash=current.previous_hash,
                event_type=current.event_type,
                anonymized_case_id=current.anonymized_case_id,
                data_hash=current.data_hash,
                evidence_id=current.evidence_id,
                report_id=current.report_id,
                custody_entry_id=current.custody_entry_id,
                created_at=current.created_at,
            )
            if not hmac.compare_digest(expected, current.record_hash):
                return ChainVerification(
                    False,
                    total,
                    verified,
                    head_hash,
                    current.id,
                    "A record does not match its hash (its content was modified)",
                )
            verified += 1
            head_hash = current.record_hash

            followers = by_previous.get(current.record_hash, [])
            if len(followers) > 1:
                return ChainVerification(
                    False,
                    total,
                    verified,
                    head_hash,
                    followers[0].id,
                    "The chain has forked: several records follow the same record",
                )
            current = followers[0] if followers else None

        if verified != total:
            return ChainVerification(
                False,
                total,
                verified,
                head_hash,
                None,
                f"{total - verified} record(s) are not linked to the chain "
                "(a record may have been removed or inserted)",
            )
        return ChainVerification(True, total, verified, head_hash, None, None)