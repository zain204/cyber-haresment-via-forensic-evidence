import uuid

from fastapi import APIRouter, Query, status

from app.api.dependencies import (
    AdminOrInvestigator,
    AdminUser,
    ComplainantOrAdmin,
    Ctx,
    CurrentUser,
    DbSession,
)
from app.core.constants import CasePriority, CaseStatus
from app.schemas.case import (
    AssignmentCreate,
    AssignmentOut,
    CaseCreate,
    CaseOut,
    CaseUpdate,
)
from app.services import case_service

router = APIRouter(prefix="/cases", tags=["Cases"])


@router.post("", response_model=CaseOut, status_code=status.HTTP_201_CREATED)
def create_case(data: CaseCreate, user: ComplainantOrAdmin, db: DbSession, ctx: Ctx):
    return case_service.create_case(db, data, user, ctx)


@router.get("", response_model=list[CaseOut])
def list_cases(
    user: CurrentUser,
    db: DbSession,
    status_filter: CaseStatus | None = Query(default=None, alias="status"),
    priority: CasePriority | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    return case_service.list_cases(
        db,
        user,
        case_status=status_filter,
        priority=priority,
        limit=limit,
        offset=offset,
    )


@router.get("/{case_id}", response_model=CaseOut)
def get_case(case_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return case_service.get_case_for_user(db, case_id, user)


@router.patch("/{case_id}", response_model=CaseOut)
def update_case(
    case_id: uuid.UUID,
    data: CaseUpdate,
    user: CurrentUser,
    db: DbSession,
    ctx: Ctx,
):
    return case_service.update_case(db, case_id, data, user, ctx)


@router.get("/{case_id}/assignments", response_model=list[AssignmentOut])
def list_assignments(case_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession):
    return case_service.list_assignments(db, case_id, user)


@router.post(
    "/{case_id}/assignments",
    response_model=AssignmentOut,
    status_code=status.HTTP_201_CREATED,
)
def assign_investigator(
    case_id: uuid.UUID,
    data: AssignmentCreate,
    admin: AdminUser,
    db: DbSession,
    ctx: Ctx,
):
    return case_service.assign_investigator(
        db, case_id, data.investigator_id, admin, ctx
    )


@router.delete(
    "/{case_id}/assignments/{investigator_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def unassign_investigator(
    case_id: uuid.UUID,
    investigator_id: uuid.UUID,
    admin: AdminUser,
    db: DbSession,
    ctx: Ctx,
):
    case_service.unassign_investigator(db, case_id, investigator_id, admin, ctx)