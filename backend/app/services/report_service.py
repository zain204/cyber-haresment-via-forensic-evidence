import hmac
import uuid
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import PurePosixPath

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core import storage
from app.core.constants import CustodyAction, EntityType, ReportStatus
from app.models.evidence import Evidence
from app.models.report import Report
from app.models.user import User
from app.repositories import (
    analysis_repository,
    evidence_repository,
    extraction_repository,
    report_repository,
    user_repository,
)
from app.schemas.common import RequestContext
from app.schemas.report import ReportCreate, ReportVerification
from app.schemas.verification import ChainVerificationOut
from app.services import (
    analysis_service,
    audit_service,
    blockchain_service,
    case_service,
    custody_service,
    encryption_service,
    hashing_service,
    integrity_service,
    pdf_service,
)
from app.utils.identifiers import generate_report_number

MAX_REPORT_EVIDENCE = 50
MAX_MESSAGES_PER_EVIDENCE = 200
MAX_MESSAGE_CHARS = 500
MAX_ENTITY_ROWS = 2000
MAX_ENTITIES_PER_TYPE = 30
SYSTEM_MESSAGE_METHOD = "whatsapp_system"

ENTITY_LABELS = {
    EntityType.PHONE: "Phone numbers",
    EntityType.EMAIL: "Email addresses",
    EntityType.USERNAME: "Usernames",
    EntityType.URL: "Links",
    EntityType.AMOUNT: "Amounts mentioned",
}


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")


def _fmt_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _fmt_original(value: datetime | None) -> str | None:
    return value.isoformat(sep=" ", timespec="seconds") if value else None


def _unique_report_number(db: Session) -> str:
    for _ in range(5):
        number = generate_report_number()
        if report_repository.get_by_number(db, number) is None:
            return number
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not generate a unique report number",
    )


def _analysis_summary(db: Session, evidence: Evidence) -> pdf_service.AnalysisSummary | None:
    results = analysis_repository.list_results_for_evidence(db, evidence.id)
    if not results:
        return None
    out = analysis_service.to_out(results[0])  # newest result
    return pdf_service.AnalysisSummary(
        category=out.category.value,
        severity=out.severity.value,
        confidence=out.confidence,
        language=out.language.value,
        model_version=out.model_version,
        review_status=out.review_status,
        effective_category=out.effective_category.value if out.effective_category else None,
        effective_severity=out.effective_severity.value if out.effective_severity else None,
        reviewer_comment=out.reviews[-1].comments if out.reviews else None,
    )


def _build_evidence_section(
    db: Session,
    evidence: Evidence,
    user: User,
    ctx: RequestContext,
    include_messages: bool,
) -> pdf_service.EvidenceSection:
    # Re-check the stored file now. The result is recorded (custody, ledger, audit).
    check = integrity_service.check_evidence(evidence)
    integrity_service.record_result(db, evidence, check, user, ctx, trigger="report")
    integrity_text = "Verified at report time" if check.matches else f"FAILED: {check.reason}"

    anchor = blockchain_service.get_upload_record(db, evidence.id)
    if anchor is None:
        ledger_text = "Not anchored on the ledger"
    elif anchor.data_hash == evidence.sha256_hash:
        ledger_text = "Anchored; ledger hash matches the stored hash"
    else:
        ledger_text = "Anchored; ledger hash DOES NOT match the stored hash"

    messages: list[pdf_service.MessageLine] = []
    total: int | None = None
    truncated = False
    if include_messages:
        rows = extraction_repository.list_messages(db, evidence.id, MAX_MESSAGES_PER_EVIDENCE, 0)
        for row in rows:
            if row.extraction_method == SYSTEM_MESSAGE_METHOD:
                continue
            messages.append(
                pdf_service.MessageLine(
                    sent_at=_fmt_original(row.sent_at),
                    sender=row.sender,
                    text=row.message_text[:MAX_MESSAGE_CHARS],
                )
            )
        summary = (evidence.parsed_metadata or {}).get("summary") or {}
        count = summary.get("message_count")
        total = count if isinstance(count, int) else None
        truncated = total is not None and total > len(rows)

    return pdf_service.EvidenceSection(
        evidence_number=evidence.evidence_number,
        filename=evidence.original_filename,
        evidence_type=evidence.evidence_type.value,
        source_platform=evidence.source_platform.value,
        sender_identifier=evidence.sender_identifier,
        original_timestamp=_fmt_original(evidence.original_timestamp),
        uploaded_at=_fmt_utc(evidence.created_at),
        file_size=evidence.file_size,
        sha256=evidence.sha256_hash,
        integrity=integrity_text,
        ledger=ledger_text,
        analysis=_analysis_summary(db, evidence),
        messages=messages,
        message_total=total,
        messages_truncated=truncated,
    )


def _collect_entities(
    db: Session, evidence_items: list[Evidence]
) -> dict[str, list[tuple[str, int]]]:
    counts: dict[EntityType, Counter] = {}
    for evidence in evidence_items:
        for entity in extraction_repository.list_entities(
            db, evidence.id, None, MAX_ENTITY_ROWS, 0
        ):
            counts.setdefault(entity.entity_type, Counter())[entity.value] += 1

    result: dict[str, list[tuple[str, int]]] = {}
    for entity_type, label in ENTITY_LABELS.items():
        counter = counts.get(entity_type)
        if counter:
            result[label] = counter.most_common(MAX_ENTITIES_PER_TYPE)
    return result


def _report_notes(include_messages: bool) -> list[str]:
    notes = [
        "Evidence hashes were re-computed from the stored (encrypted) files when this report was generated.",
        "The SHA-256 of this PDF is recorded on the audit ledger. Use the report verification "
        "endpoint to check that this document was not changed.",
        "AI results are decision support only. The 'Result after review' column shows the "
        "human reviewer's decision.",
        "Message times come from the uploaded files and use the timezone assumed during parsing.",
        "Text in Urdu script and emoji cannot be shown in this PDF and appear as '?'. "
        "Refer to the original evidence for the exact content.",
    ]
    if include_messages:
        notes.append(
            f"Message text is shortened to {MAX_MESSAGE_CHARS} characters and at most "
            f"{MAX_MESSAGES_PER_EVIDENCE} entries per evidence item are shown."
        )
    return notes


def generate_report(
    db: Session,
    case_id: uuid.UUID,
    data: ReportCreate,
    user: User,
    ctx: RequestContext,
) -> Report:
    case = case_service.get_case_for_user(db, case_id, user)
    evidence_items = sorted(
        evidence_repository.list_for_case(db, case.id), key=lambda item: item.created_at
    )
    if not evidence_items:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This case has no evidence yet, so a report cannot be generated",
        )
    if len(evidence_items) > MAX_REPORT_EVIDENCE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A report can include at most {MAX_REPORT_EVIDENCE} evidence items",
        )

    report_number = _unique_report_number(db)
    title = (data.title or "").strip() or f"Forensic Report - {case.case_number}"
    summary = (data.summary or "").strip() or None

    sections = [
        _build_evidence_section(db, evidence, user, ctx, data.include_messages)
        for evidence in evidence_items
    ]
    chain = blockchain_service.verify_chain(db)
    complainant = user_repository.get_by_id(db, case.complainant_id)

    report_data = pdf_service.ReportData(
        report_number=report_number,
        title=title,
        generated_at=_fmt_utc(datetime.now(timezone.utc)),
        generated_by=user.full_name,
        case_number=case.case_number,
        case_title=case.title,
        case_description=case.description,
        case_status=case.status.value,
        case_priority=case.priority.value,
        incident_date=_fmt_original(case.incident_date),
        accused_identifier=case.accused_identifier,
        complainant_name=complainant.full_name if complainant else "Unknown",
        summary=summary,
        evidence=sections,
        entities=_collect_entities(db, evidence_items),
        ledger_valid=chain.valid,
        ledger_records=chain.total_records,
        ledger_head=chain.head_hash,
        ledger_reason=chain.reason,
        notes=_report_notes(data.include_messages),
    )
    pdf_bytes = pdf_service.build_report_pdf(report_data)

    digest = hashing_service.sha256_hex(pdf_bytes)
    stored_filename = f"{uuid.uuid4().hex}.enc"
    file_path = storage.save_report_file(stored_filename, encryption_service.encrypt(pdf_bytes))

    try:
        report = report_repository.create(
            db,
            report_number=report_number,
            case_id=case.id,
            generated_by=user.id,
            title=title,
            summary=summary,
            status=ReportStatus.FINAL,
            file_path=file_path,
            file_sha256=digest,
        )
        for evidence in evidence_items:
            custody_service.record(
                db,
                evidence_id=evidence.id,
                performed_by=user.id,
                action=CustodyAction.REPORT_GENERATED,
                description=f"Included in report {report_number}",
                ip_address=ctx.ip_address,
            )
        blockchain_service.anchor_report(db, report, digest)
        audit_service.log_event(
            db,
            "report.generate",
            user_id=user.id,
            resource_type="report",
            resource_id=str(report.id),
            ip_address=ctx.ip_address,
            user_agent=ctx.user_agent,
            details={
                "report_number": report_number,
                "case_id": str(case.id),
                "evidence_count": len(evidence_items),
                "sha256": digest,
            },
        )
        db.commit()
    except Exception:
        db.rollback()
        storage.delete_report_file(stored_filename)
        raise

    db.refresh(report)
    return report


def list_reports(db: Session, case_id: uuid.UUID, user: User) -> list[Report]:
    case = case_service.get_case_for_user(db, case_id, user)
    return report_repository.list_for_case(db, case.id)


def get_report_for_user(db: Session, report_id: uuid.UUID, user: User) -> Report:
    report = report_repository.get_by_id(db, report_id)
    if report is None:
        raise _not_found()
    try:
        case_service.get_case_for_user(db, report.case_id, user)
    except HTTPException as exc:
        # 404 (not 403) so that users cannot discover which report IDs exist
        raise _not_found() from exc
    return report


def _check_report_file(report: Report) -> tuple[bytes | None, str | None, str | None]:
    """Return (pdf bytes, computed hash, problem). Bytes are set only if the hash matches."""
    if not report.file_path or not report.file_sha256:
        return None, None, "The report file is missing"
    stored_filename = PurePosixPath(report.file_path).name
    try:
        data = encryption_service.decrypt(storage.read_report_file(stored_filename))
    except FileNotFoundError:
        return None, None, "The stored report file is missing"
    except ValueError:
        return None, None, "The report file could not be decrypted (it may be corrupted or modified)"

    computed = hashing_service.sha256_hex(data)
    if not hmac.compare_digest(computed, report.file_sha256):
        return None, computed, "Hash mismatch: the report differs from the one that was generated"
    return data, computed, None


def download_report(
    db: Session, report_id: uuid.UUID, user: User, ctx: RequestContext
) -> tuple[Report, bytes]:
    report = get_report_for_user(db, report_id, user)
    data, _computed, problem = _check_report_file(report)

    if data is None:
        audit_service.log_event(
            db,
            "report.integrity_failed",
            user_id=user.id,
            resource_type="report",
            resource_id=str(report.id),
            ip_address=ctx.ip_address,
            user_agent=ctx.user_agent,
            details={"reason": problem},
        )
        db.commit()  # keep the failed check on record before returning the error
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Integrity check failed: this report may have been modified",
        )

    audit_service.log_event(
        db,
        "report.download",
        user_id=user.id,
        resource_type="report",
        resource_id=str(report.id),
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
    )
    db.commit()
    return report, data


def verify_report(db: Session, report_id: uuid.UUID, user: User) -> ReportVerification:
    """Read-only proof: file vs database hash, file vs ledger hash, and ledger integrity."""
    report = get_report_for_user(db, report_id, user)
    data, computed, problem = _check_report_file(report)

    anchor = blockchain_service.get_report_record(db, report.id)
    ledger_matches = (
        anchor is not None
        and computed is not None
        and hmac.compare_digest(anchor.data_hash, computed)
    )
    chain = blockchain_service.verify_chain(db)

    file_ok = data is not None
    if not file_ok or (anchor is not None and not ledger_matches):
        verdict = "tampered"
    elif not chain.valid:
        verdict = "ledger_compromised"
    elif anchor is None:
        verdict = "not_anchored"
    else:
        verdict = "authentic"

    return ReportVerification(
        report_id=report.id,
        report_number=report.report_number,
        verdict=verdict,
        file_matches_database=file_ok,
        file_reason=problem,
        ledger_record_found=anchor is not None,
        ledger_matches_file=ledger_matches,
        chain=ChainVerificationOut(**asdict(chain)),
        checked_at=datetime.now(timezone.utc),
    )