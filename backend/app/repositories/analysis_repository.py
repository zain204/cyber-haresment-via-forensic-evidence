import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.analysis_result import AnalysisResult
from app.models.analysis_review import AnalysisReview


def add_result(db: Session, **fields) -> AnalysisResult:
    result = AnalysisResult(**fields)
    db.add(result)
    db.flush()
    return result


def get_result(db: Session, analysis_id: uuid.UUID) -> AnalysisResult | None:
    stmt = (
        select(AnalysisResult)
        .options(selectinload(AnalysisResult.reviews))
        .where(AnalysisResult.id == analysis_id)
    )
    return db.scalar(stmt)


def list_results_for_evidence(db: Session, evidence_id: uuid.UUID) -> list[AnalysisResult]:
    stmt = (
        select(AnalysisResult)
        .options(selectinload(AnalysisResult.reviews))
        .where(AnalysisResult.evidence_id == evidence_id)
        .order_by(AnalysisResult.created_at.desc())
    )
    return list(db.scalars(stmt))


def add_review(db: Session, **fields) -> AnalysisReview:
    review = AnalysisReview(**fields)
    db.add(review)
    db.flush()
    return review