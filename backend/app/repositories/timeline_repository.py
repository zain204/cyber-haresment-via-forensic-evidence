import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.constants import CustodyAction
from app.models.analysis_result import AnalysisResult
from app.models.analysis_review import AnalysisReview
from app.models.custody_entry import CustodyEntry
from app.models.extracted_message import ExtractedMessage

SYSTEM_MESSAGE_METHOD = "whatsapp_system"


def list_custody_entries(
    db: Session, evidence_ids: list[uuid.UUID], limit: int
) -> list[CustodyEntry]:
    if not evidence_ids:
        return []
    stmt = (
        select(CustodyEntry)
        .where(
            CustodyEntry.evidence_id.in_(evidence_ids),
            CustodyEntry.action != CustodyAction.UPLOADED,  # uploads are shown as evidence events
        )
        .order_by(CustodyEntry.created_at)
        .limit(limit)
    )
    return list(db.scalars(stmt))


def list_dated_messages(
    db: Session, evidence_ids: list[uuid.UUID], limit: int
) -> list[ExtractedMessage]:
    if not evidence_ids:
        return []
    stmt = (
        select(ExtractedMessage)
        .where(
            ExtractedMessage.evidence_id.in_(evidence_ids),
            ExtractedMessage.sent_at.is_not(None),
            ExtractedMessage.extraction_method != SYSTEM_MESSAGE_METHOD,
        )
        .order_by(ExtractedMessage.sent_at, ExtractedMessage.sequence_no)
        .limit(limit)
    )
    return list(db.scalars(stmt))


def count_undated_messages(db: Session, evidence_ids: list[uuid.UUID]) -> int:
    if not evidence_ids:
        return 0
    stmt = (
        select(func.count())
        .select_from(ExtractedMessage)
        .where(
            ExtractedMessage.evidence_id.in_(evidence_ids),
            ExtractedMessage.sent_at.is_(None),
            ExtractedMessage.extraction_method != SYSTEM_MESSAGE_METHOD,
        )
    )
    return db.scalar(stmt) or 0


def list_analysis_results(
    db: Session, evidence_ids: list[uuid.UUID], limit: int
) -> list[AnalysisResult]:
    if not evidence_ids:
        return []
    stmt = (
        select(AnalysisResult)
        .where(AnalysisResult.evidence_id.in_(evidence_ids))
        .order_by(AnalysisResult.created_at)
        .limit(limit)
    )
    return list(db.scalars(stmt))


def list_reviews(
    db: Session, evidence_ids: list[uuid.UUID], limit: int
) -> list[tuple[AnalysisReview, uuid.UUID]]:
    """Return (review, evidence_id) pairs."""
    if not evidence_ids:
        return []
    stmt = (
        select(AnalysisReview, AnalysisResult.evidence_id)
        .join(AnalysisResult, AnalysisResult.id == AnalysisReview.analysis_result_id)
        .where(AnalysisResult.evidence_id.in_(evidence_ids))
        .order_by(AnalysisReview.created_at)
        .limit(limit)
    )
    return [(review, evidence_id) for review, evidence_id in db.execute(stmt).all()]