import hmac
import uuid
from dataclasses import asdict
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.verification import (
    ChainVerificationOut,
    EvidenceAuthenticityOut,
    LedgerRecordOut,
)
from app.services import blockchain_service, evidence_service, integrity_service


def evidence_authenticity(
    db: Session, evidence_id: uuid.UUID, user: User
) -> EvidenceAuthenticityOut:
    """Read-only proof: file vs database hash, file vs ledger hash, and ledger integrity."""
    evidence = evidence_service.get_evidence_for_user(db, evidence_id, user)

    check = integrity_service.check_evidence(evidence)
    anchor = blockchain_service.get_upload_record(db, evidence.id)
    ledger_matches = (
        anchor is not None
        and check.computed_hash is not None
        and hmac.compare_digest(anchor.data_hash, check.computed_hash)
    )
    chain = blockchain_service.verify_chain(db)

    if not check.matches or (anchor is not None and not ledger_matches):
        verdict = "tampered"
    elif not chain.valid:
        verdict = "ledger_compromised"
    elif anchor is None:
        verdict = "not_anchored"
    else:
        verdict = "authentic"

    records = blockchain_service.list_records_for_evidence(db, evidence.id)
    return EvidenceAuthenticityOut(
        evidence_id=evidence.id,
        evidence_number=evidence.evidence_number,
        verdict=verdict,
        file_matches_database=check.matches,
        file_reason=check.reason,
        ledger_record_found=anchor is not None,
        ledger_matches_file=ledger_matches,
        chain=ChainVerificationOut(**asdict(chain)),
        ledger_records=[LedgerRecordOut.model_validate(r) for r in records],
        checked_at=datetime.now(timezone.utc),
    )