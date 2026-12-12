import uuid

from fastapi import APIRouter, Query

from app.api.dependencies import AdminOrInvestigator, DbSession
from app.schemas.timeline import TimelineOut
from app.services import timeline_service

router = APIRouter(tags=["Timeline"])


@router.get("/cases/{case_id}/timeline", response_model=TimelineOut)
def get_case_timeline(
    case_id: uuid.UUID,
    user: AdminOrInvestigator,
    db: DbSession,
    include_messages: bool = True,
    limit: int = Query(500, ge=1, le=2000),
    offset: int = Query(0, ge=0),
):
    return timeline_service.get_case_timeline(
        db,
        case_id,
        user,
        include_messages=include_messages,
        limit=limit,
        offset=offset,
    )