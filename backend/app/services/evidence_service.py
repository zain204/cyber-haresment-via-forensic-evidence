import uuid
from datetime import datetime

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core import storage
from app.core.config import settings
from app.core.constants import CaseStatus, CustodyAction, SourcePlatform
from app.models.case import Case
from app.models.custody_entry import CustodyEntry
from app.models.evidence import Evidence
from app.models.user import User
from app.repositories import case_repository, evidence_repository
from app.schemas.common import RequestContext
from app.services import (
    audit_service,
    blockchain_service,
    case_service,
    custody_service,
    encryption_service,
    hashing_service,
    integrity_service,
)
from app.utils import file_utils
from app.utils.identifiers import generate_evidence_number
from app.utils.validators import validate_evidence_file


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found")


def _case_not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")


def _unique_evidence_number(db: Session) -> str:
    for _ in range(5):
        number = generate_evidence_number()
        if evidence_repository.get_by_number(db, number) is None:
            return number
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not generate a unique evidence number",
    )


def _get_accessible_case(db: Session, case_id: uuid.UUID, user: User) -> Case:
    case = case_repository.get_by_id(db, case_id)
    if case is None or not case_service.can_access_case(db, case, user):
        raise _case_not_found()
    return case


def get_evidence_for_user(db: Session, evidence_id: uuid.UUID, user: User) -> Evidence:
    evidence = evidence_repository.get_by_id(db, evidence_id)
    if evidence is None:
        raise _not_found()
    case = case_repository.get_by_id(db, evidence.case_id)
    # 404 (not 403) so that users cannot discover which evidence IDs exist
    if case is None or not case_service.can_access_case(db, case, user):
        raise _not_found()
    return evidence


def upload_evidence(
    db: Session,
    case_id: uuid.UUID,
    file: UploadFile,
    *,
    source_platform: SourcePlatform,
    sender_identifier: str | None,
    original_timestamp: datetime | None,
    description: str | None,
    user: User,
    ctx: RequestContext,
) -> Evidence:
    case = _get_accessible_case(db, case_id, user)
    if case.status == CaseStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Evidence cannot be added to a closed case",
        )

    data = file_utils.read_upload_limited(file, settings.MAX_UPLOAD_MB * 1024 * 1024)
    original_filename = file_utils.sanitize_filename(file.filename)
    try:
        evidence_type, mime_type = validate_evidence_file(original_filename, data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    # The hash is taken from the original (plain) content, before encryption
    digest = hashing_service.sha256_hex(data)
    evidence_repository.lock_case_hash(db, case.id, digest)
    duplicate = evidence_repository.get_by_hash_in_case(db, case.id, digest)
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This file was already uploaded to this case ({duplicate.evidence_number})",
        )

    # Random name on disk: the user-supplied filename is never used as a path
    stored_filename = f"{uuid.uuid4().hex}.enc"
    storage_path = storage.save_evidence_file(
        stored_filename, encryption_service.encrypt(data)
    )

    try:
        evidence = evidence_repository.create(
            db,
            evidence_number=_unique_evidence_number(db),
            case_id=case.id,
            uploaded_by=user.id,
            original_filename=original_filename,
            stored_filename=stored_filename,
            storage_path=storage_path,
            file_size=len(data),
            mime_type=mime_type,
            evidence_type=evidence_type,
            source_platform=source_platform,
            sender_identifier=(sender_identifier or "").strip() or None,
            original_timestamp=original_timestamp,
            description=(description or "").strip() or None,
            sha256_hash=digest,
            is_encrypted=True,
        )
        custody_entry = custody_service.record(
            db,
            evidence_id=evidence.id,
            performed_by=user.id,
            action=CustodyAction.UPLOADED,
            description=f"Uploaded '{original_filename}' (SHA-256: {digest})",
            ip_address=ctx.ip_address,
        )
        blockchain_service.anchor_upload(db, evidence, custody_entry)
        audit_service.log_event(
            db,
            "evidence.upload",
            user_id=user.id,
            resource_type="evidence",
            resource_id=str(evidence.id),
            ip_address=ctx.ip_address,
            user_agent=ctx.user_agent,
            details={"case_id": str(case.id), "evidence_number": evidence.evidence_number},
        )
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_evidence_file(stored_filename)
        raise

    db.refresh(evidence)
    return evidence


def list_evidence(db: Session, case_id: uuid.UUID, user: User) -> list[Evidence]:
    case = _get_accessible_case(db, case_id, user)
    return evidence_repository.list_for_case(db, case.id)


def list_custody(db: Session, evidence_id: uuid.UUID, user: User) -> list[CustodyEntry]:
    evidence = get_evidence_for_user(db, evidence_id, user)
    return custody_service.list_for_evidence(db, evidence.id)


def download_evidence(
    db: Session, evidence_id: uuid.UUID, user: User, ctx: RequestContext
) -> tuple[Evidence, bytes]:
    evidence = get_evidence_for_user(db, evidence_id, user)

    check = integrity_service.check_evidence(evidence)
    if not check.matches or check.data is None:
        integrity_service.record_result(db, evidence, check, user, ctx, trigger="download")
        db.commit()  # keep the failed check on record before returning the error
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Integrity check failed: this evidence may have been modified",
        )

    custody_entry = custody_service.record(
        db,
        evidence_id=evidence.id,
        performed_by=user.id,
        action=CustodyAction.DOWNLOADED,
        description="Evidence file downloaded",
        ip_address=ctx.ip_address,
    )
    blockchain_service.anchor_transfer(db, evidence, custody_entry)
    audit_service.log_event(
        db,
        "evidence.download",
        user_id=user.id,
        resource_type="evidence",
        resource_id=str(evidence.id),
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
    )
    db.commit()
    return evidence, check.data


def verify_evidence(
    db: Session, evidence_id: uuid.UUID, user: User, ctx: RequestContext
) -> tuple[Evidence, integrity_service.IntegrityCheck]:
    evidence = get_evidence_for_user(db, evidence_id, user)
    check = integrity_service.check_evidence(evidence)
    integrity_service.record_result(db, evidence, check, user, ctx, trigger="manual")
    db.commit()
    db.refresh(evidence)
    return evidence, check
