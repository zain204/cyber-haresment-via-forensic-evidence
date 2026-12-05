import hmac
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core import storage
from app.core.constants import CustodyAction, IntegrityStatus
from app.models.evidence import Evidence
from app.models.user import User
from app.schemas.common import RequestContext
from app.services import (
    audit_service,
    blockchain_service,
    custody_service,
    encryption_service,
    hashing_service,
)


@dataclass(frozen=True)
class IntegrityCheck:
    data: bytes | None  # decrypted content, only set when the hash matches
    stored_hash: str
    computed_hash: str | None
    matches: bool
    reason: str | None


def check_evidence(evidence: Evidence) -> IntegrityCheck:
    """Decrypt the stored file and compare its SHA-256 with the hash saved at upload."""
    try:
        encrypted = storage.read_evidence_file(evidence.stored_filename)
        data = encryption_service.decrypt(encrypted)
    except FileNotFoundError:
        return IntegrityCheck(None, evidence.sha256_hash, None, False, "Stored file is missing")
    except ValueError:
        return IntegrityCheck(
            None,
            evidence.sha256_hash,
            None,
            False,
            "File could not be decrypted (it may be corrupted or modified)",
        )

    computed = hashing_service.sha256_hex(data)
    matches = hmac.compare_digest(computed, evidence.sha256_hash)
    return IntegrityCheck(
        data if matches else None,
        evidence.sha256_hash,
        computed,
        matches,
        None if matches else "Hash mismatch: the content differs from the original upload",
    )


def record_result(
    db: Session,
    evidence: Evidence,
    check: IntegrityCheck,
    user: User,
    ctx: RequestContext,
    *,
    trigger: str,
) -> None:
    """Save the verification outcome in the evidence row, custody log, ledger and audit log."""
    evidence.last_verified_at = datetime.now(timezone.utc)
    evidence.integrity_status = (
        IntegrityStatus.VERIFIED if check.matches else IntegrityStatus.TAMPERED
    )
    outcome = "passed" if check.matches else f"FAILED ({check.reason})"

    entry = custody_service.record(
        db,
        evidence_id=evidence.id,
        performed_by=user.id,
        action=CustodyAction.VERIFIED,
        description=f"Integrity check ({trigger}) {outcome}",
        ip_address=ctx.ip_address,
    )
    blockchain_service.anchor_verification(
        db, evidence, entry, matches=check.matches, computed_hash=check.computed_hash
    )
    audit_service.log_event(
        db,
        "evidence.verify",
        user_id=user.id,
        resource_type="evidence",
        resource_id=str(evidence.id),
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
        details={"trigger": trigger, "matches": check.matches},
    )