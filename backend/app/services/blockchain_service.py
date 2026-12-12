import hashlib
import hmac
import json
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.blockchain.base import ChainVerification, LedgerAdapter, LedgerEntry
from app.blockchain.local_ledger_adapter import LocalLedgerAdapter
from app.core.config import settings
from app.core.constants import LedgerEventType
from app.models.blockchain_record import BlockchainRecord
from app.models.custody_entry import CustodyEntry
from app.models.evidence import Evidence
from app.models.report import Report
from app.repositories import blockchain_repository

# To use an Ethereum ledger later, only this line changes.
_ledger: LedgerAdapter = LocalLedgerAdapter()


def anonymize_case_id(case_id: uuid.UUID) -> str:
    """Keyed hash of the case ID, so the ledger never exposes real case identifiers."""
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"), str(case_id).encode("utf-8"), hashlib.sha256
    ).hexdigest()


def hash_payload(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def anchor_upload(db: Session, evidence: Evidence, custody_entry: CustodyEntry) -> BlockchainRecord:
    """The ledger stores the file's SHA-256, so it can be compared with the file later."""
    return _ledger.append(
        db,
        LedgerEntry(
            event_type=LedgerEventType.UPLOADED,
            anonymized_case_id=anonymize_case_id(evidence.case_id),
            data_hash=evidence.sha256_hash,
            evidence_id=evidence.id,
            custody_entry_id=custody_entry.id,
        ),
    )


def anchor_transfer(db: Session, evidence: Evidence, custody_entry: CustodyEntry) -> BlockchainRecord:
    data_hash = hash_payload(
        {
            "evidence_sha256": evidence.sha256_hash,
            "custody_entry_id": str(custody_entry.id),
            "action": custody_entry.action.value,
        }
    )
    return _ledger.append(
        db,
        LedgerEntry(
            event_type=LedgerEventType.TRANSFERRED,
            anonymized_case_id=anonymize_case_id(evidence.case_id),
            data_hash=data_hash,
            evidence_id=evidence.id,
            custody_entry_id=custody_entry.id,
        ),
    )


def anchor_verification(
    db: Session,
    evidence: Evidence,
    custody_entry: CustodyEntry,
    *,
    matches: bool,
    computed_hash: str | None,
) -> BlockchainRecord:
    data_hash = hash_payload(
        {
            "evidence_sha256": evidence.sha256_hash,
            "computed_sha256": computed_hash,
            "matches": matches,
            "custody_entry_id": str(custody_entry.id),
        }
    )
    return _ledger.append(
        db,
        LedgerEntry(
            event_type=LedgerEventType.VERIFIED,
            anonymized_case_id=anonymize_case_id(evidence.case_id),
            data_hash=data_hash,
            evidence_id=evidence.id,
            custody_entry_id=custody_entry.id,
        ),
    )


def anchor_report(db: Session, report: Report, file_sha256: str) -> BlockchainRecord:
    """The ledger stores the SHA-256 of the report PDF."""
    return _ledger.append(
        db,
        LedgerEntry(
            event_type=LedgerEventType.REPORT_GENERATED,
            anonymized_case_id=anonymize_case_id(report.case_id),
            data_hash=file_sha256,
            report_id=report.id,
        ),
    )


def verify_chain(db: Session) -> ChainVerification:
    return _ledger.verify_chain(db)


def get_upload_record(db: Session, evidence_id: uuid.UUID) -> BlockchainRecord | None:
    return blockchain_repository.get_upload_record(db, evidence_id)


def get_report_record(db: Session, report_id: uuid.UUID) -> BlockchainRecord | None:
    return blockchain_repository.get_report_record(db, report_id)


def list_records_for_evidence(db: Session, evidence_id: uuid.UUID) -> list[BlockchainRecord]:
    return blockchain_repository.list_for_evidence(db, evidence_id)