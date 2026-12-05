import uuid

from fastapi import APIRouter, status

from app.api.dependencies import AdminOrInvestigator, Ctx, DbSession
from app.schemas.review import ReviewCreate, ReviewOut
from app.services import review_service

router = APIRouter(prefix="/analysis", tags=["Reviews"])


@router.post(
    "/{analysis_id}/reviews",
    response_model=ReviewOut,
    status_code=status.HTTP_201_CREATED,
)
def create_review(
    analysis_id: uuid.UUID,
    data: ReviewCreate,
    user: AdminOrInvestigator,
    db: DbSession,
    ctx: Ctx,
):
    return review_service.create_review(db, analysis_id, data, user, ctx)


@router.get("/{analysis_id}/reviews", response_model=list[ReviewOut])
def list_reviews(analysis_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession):
    return review_service.list_reviews(db, analysis_id, user)