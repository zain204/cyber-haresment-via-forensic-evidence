import uuid

from sqlalchemy.orm import Session

from app.core.constants import CustodyAction, ReviewDecision
from app.models.analysis_review import AnalysisReview
from app.models.user import User
from app.repositories import analysis_repository
from app.schemas.common import RequestContext
from app.schemas.review import ReviewCreate
from app.services import analysis_service, audit_service, custody_service


def create_review(
    db: Session,
    analysis_id: uuid.UUID,
    data: ReviewCreate,
    user: User,
    ctx: RequestContext,
) -> AnalysisReview:
    result = analysis_service.get_result_for_user(db, analysis_id, user)

    if data.decision == ReviewDecision.CONFIRMED:
        final_category, final_severity = result.category, result.severity
    elif data.decision == ReviewDecision.MODIFIED:
        final_category = data.final_category or result.category
        final_severity = data.final_severity or result.severity
    else:  # rejected: the AI result is discarded
        final_category, final_severity = None, None

    review = analysis_repository.add_review(
        db,
        analysis_result_id=result.id,
        reviewer_id=user.id,
        decision=data.decision,
        final_category=final_category,
        final_severity=final_severity,
        comments=(data.comments or "").strip() or None,
    )
    custody_service.record(
        db,
        evidence_id=result.evidence_id,
        performed_by=user.id,
        action=CustodyAction.REVIEWED,
        description=f"AI analysis result reviewed: {data.decision.value}",
        ip_address=ctx.ip_address,
    )
    audit_service.log_event(
        db,
        "analysis.review",
        user_id=user.id,
        resource_type="analysis_result",
        resource_id=str(result.id),
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
        details={
            "decision": data.decision.value,
            "final_category": final_category.value if final_category else None,
            "final_severity": final_severity.value if final_severity else None,
        },
    )
    db.commit()
    db.refresh(review)
    return review


def list_reviews(db: Session, analysis_id: uuid.UUID, user: User) -> list[AnalysisReview]:
    result = analysis_service.get_result_for_user(db, analysis_id, user)
    return sorted(result.reviews, key=lambda review: review.created_at)