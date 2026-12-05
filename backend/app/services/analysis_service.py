import uuid
from pathlib import PurePosixPath
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import (
    CustodyAction,
    EvidenceStatus,
    EvidenceType,
    Language,
    ReviewDecision,
)
from app.models.analysis_result import AnalysisResult
from app.models.evidence import Evidence
from app.models.user import User
from app.repositories import analysis_repository, extraction_repository
from app.schemas.analysis import AnalysisResultOut, ProcessResult
from app.schemas.common import RequestContext
from app.schemas.review import ReviewOut
from app.services import (
    ai_client,
    audit_service,
    custody_service,
    evidence_service,
    integrity_service,
    parsing_service,
)

MESSAGE_PAGE_SIZE = 500
MAX_STORED_OCR_CHARS = 100_000
SYSTEM_MESSAGE_METHOD = "whatsapp_system"


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, detail="Analysis result not found"
    )


def _source_kind(evidence: Evidence) -> str:
    if evidence.evidence_type == EvidenceType.SCREENSHOT:
        return "image"
    if evidence.evidence_type in (EvidenceType.EMAIL, EvidenceType.CHAT_EXPORT):
        return "text"
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Analysis is not supported yet for '{evidence.evidence_type.value}' evidence",
    )


def _read_intact_file(
    db: Session, evidence: Evidence, user: User, ctx: RequestContext
) -> bytes:
    """Return the decrypted file, or fail if its integrity check does not pass."""
    check = integrity_service.check_evidence(evidence)
    if not check.matches or check.data is None:
        integrity_service.record_result(db, evidence, check, user, ctx, trigger="analyze")
        db.commit()  # keep the failed check on record before returning the error
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Integrity check failed: this evidence may have been modified, so it was not analyzed",
        )
    return check.data


def _collect_message_text(db: Session, evidence: Evidence) -> tuple[str, dict[str, Any]]:
    """Build the text to classify from the extracted messages, up to a size limit."""
    limit = settings.MAX_ANALYSIS_CHARS
    lines: list[str] = []
    used_chars = 0
    used_messages = 0
    truncated = False
    offset = 0

    while True:
        page = extraction_repository.list_messages(db, evidence.id, MESSAGE_PAGE_SIZE, offset)
        if not page:
            break
        for message in page:
            if message.extraction_method == SYSTEM_MESSAGE_METHOD:
                continue
            line = (
                f"{message.sender}: {message.message_text}"
                if message.sender
                else message.message_text
            )
            room = limit - used_chars
            if room <= 0:
                truncated = True
                break
            if len(line) > room:
                line = line[:room]
                truncated = True
            lines.append(line)
            used_chars += len(line) + 1
            used_messages += 1
            if truncated:
                break
        if truncated or len(page) < MESSAGE_PAGE_SIZE:
            break
        offset += MESSAGE_PAGE_SIZE

    stats = {"messages_analyzed": used_messages, "truncated": truncated}
    return "\n".join(lines).strip(), stats


def analyze_evidence(
    db: Session, evidence_id: uuid.UUID, user: User, ctx: RequestContext
) -> AnalysisResult:
    evidence = evidence_service.get_evidence_for_user(db, evidence_id, user)
    source = _source_kind(evidence)
    data = _read_intact_file(db, evidence, user, ctx)

    ocr = None
    ocr_text: str | None = None
    details: dict[str, Any] = {"source": source}

    if source == "image":
        extension = PurePosixPath(evidence.original_filename.lower()).suffix or ".png"
        # The user-supplied filename is not sent to the AI service
        ocr = ai_client.run_ocr(data, f"evidence{extension}", evidence.mime_type)
        full_text = ocr.text.strip()
        if not full_text:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="No text could be read from this image",
            )
        text = full_text[: settings.MAX_ANALYSIS_CHARS]
        ocr_text = full_text[:MAX_STORED_OCR_CHARS]
        details["truncated"] = len(full_text) > len(text)
        details["ocr_model_version"] = ocr.model_version
        details["ocr_confidence"] = ocr.confidence
    else:
        text, stats = _collect_message_text(db, evidence)
        details.update(stats)
        if not text:
            if evidence.parsed_metadata is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This evidence has not been parsed yet. Run /parse (or /process) first",
                )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="No readable messages were found to analyze",
            )

    classification = ai_client.classify_text(text)

    language = classification.language
    if language == Language.UNKNOWN and ocr is not None:
        language = ocr.language
    details["characters_analyzed"] = len(text)
    if classification.scores:
        details["scores"] = classification.scores

    result = analysis_repository.add_result(
        db,
        evidence_id=evidence.id,
        language=language,
        category=classification.category,
        severity=classification.severity,
        confidence=classification.confidence,
        ocr_text=ocr_text,
        model_version=classification.model_version,
        details=details,
    )
    evidence.status = EvidenceStatus.ANALYZED

    # The AI category is kept out of the custody log because complainants can read it
    custody_service.record(
        db,
        evidence_id=evidence.id,
        performed_by=user.id,
        action=CustodyAction.ANALYZED,
        description=f"AI analysis completed (model {classification.model_version})",
        ip_address=ctx.ip_address,
    )
    audit_service.log_event(
        db,
        "evidence.analyze",
        user_id=user.id,
        resource_type="evidence",
        resource_id=str(evidence.id),
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
        details={
            "analysis_id": str(result.id),
            "category": classification.category.value,
            "severity": classification.severity.value,
        },
    )
    db.commit()
    db.refresh(result)
    return result


def process_evidence(
    db: Session, evidence_id: uuid.UUID, user: User, ctx: RequestContext
) -> ProcessResult:
    parse_result = parsing_service.parse_evidence(db, evidence_id, user, ctx)
    result = analyze_evidence(db, evidence_id, user, ctx)
    return ProcessResult(parse=parse_result, analysis=to_out(result))


def to_out(result: AnalysisResult) -> AnalysisResultOut:
    """Build the API response, including the result after human review."""
    reviews = sorted(result.reviews, key=lambda review: review.created_at)
    latest = reviews[-1] if reviews else None

    if latest is None:
        review_status = "pending"
        effective_category, effective_severity = result.category, result.severity
    elif latest.decision == ReviewDecision.REJECTED:
        review_status = "rejected"
        effective_category, effective_severity = None, None
    else:
        review_status = latest.decision.value
        effective_category = latest.final_category or result.category
        effective_severity = latest.final_severity or result.severity

    return AnalysisResultOut(
        id=result.id,
        evidence_id=result.evidence_id,
        language=result.language,
        category=result.category,
        severity=result.severity,
        confidence=result.confidence,
        ocr_text=result.ocr_text,
        model_version=result.model_version,
        details=result.details,
        created_at=result.created_at,
        review_status=review_status,
        effective_category=effective_category,
        effective_severity=effective_severity,
        reviews=[ReviewOut.model_validate(review) for review in reviews],
    )


def get_result_for_user(db: Session, analysis_id: uuid.UUID, user: User) -> AnalysisResult:
    result = analysis_repository.get_result(db, analysis_id)
    if result is None:
        raise _not_found()
    try:
        evidence_service.get_evidence_for_user(db, result.evidence_id, user)
    except HTTPException as exc:
        # 404 (not 403) so that users cannot discover which analysis IDs exist
        raise _not_found() from exc
    return result


def get_analysis(db: Session, analysis_id: uuid.UUID, user: User) -> AnalysisResultOut:
    return to_out(get_result_for_user(db, analysis_id, user))


def list_analysis(
    db: Session, evidence_id: uuid.UUID, user: User
) -> list[AnalysisResultOut]:
    evidence = evidence_service.get_evidence_for_user(db, evidence_id, user)
    results = analysis_repository.list_results_for_evidence(db, evidence.id)
    return [to_out(result) for result in results]