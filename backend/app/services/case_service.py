import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.constants import CasePriority, CaseStatus, UserRole
from app.models.case import Case
from app.models.case_assignment import CaseAssignment
from app.models.user import User
from app.repositories import case_repository, user_repository
from app.schemas.case import CaseCreate, CaseUpdate
from app.schemas.common import RequestContext
from app.services import audit_service
from app.utils.identifiers import generate_case_number

# Non-admin users can only move a case along these paths
ALLOWED_TRANSITIONS: dict[CaseStatus, set[CaseStatus]] = {
    CaseStatus.SUBMITTED: {CaseStatus.UNDER_INVESTIGATION, CaseStatus.CLOSED},
    CaseStatus.UNDER_INVESTIGATION: {CaseStatus.RESOLVED, CaseStatus.CLOSED},
    CaseStatus.RESOLVED: {CaseStatus.UNDER_INVESTIGATION, CaseStatus.CLOSED},
    CaseStatus.CLOSED: set(),
}

COMPLAINANT_FIELDS = {"title", "description", "accused_identifier", "incident_date"}
INVESTIGATOR_FIELDS = {"status", "priority"}
NON_NULLABLE_FIELDS = {"title", "description", "status", "priority"}


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")


def _can_access(db: Session, case: Case, user: User) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    if user.role == UserRole.COMPLAINANT:
        return case.complainant_id == user.id
    if user.role == UserRole.INVESTIGATOR:
        return case_repository.has_active_assignment(db, case.id, user.id)
    return False


def get_case_for_user(db: Session, case_id: uuid.UUID, user: User) -> Case:
    case = case_repository.get_by_id(db, case_id)
    # 404 (not 403) so that users cannot discover which case IDs exist
    if case is None or not _can_access(db, case, user):
        raise _not_found()
    return case


def _unique_case_number(db: Session) -> str:
    for _ in range(5):
        number = generate_case_number()
        if case_repository.get_by_number(db, number) is None:
            return number
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not generate a unique case number",
    )


def create_case(
    db: Session, data: CaseCreate, user: User, ctx: RequestContext
) -> Case:
    if user.role == UserRole.COMPLAINANT:
        if data.complainant_id is not None and data.complainant_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only create cases for yourself",
            )
        complainant_id = user.id
    elif user.role == UserRole.ADMIN:
        if data.complainant_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="complainant_id is required when an admin creates a case",
            )
        complainant = user_repository.get_by_id(db, data.complainant_id)
        if (
            complainant is None
            or complainant.role != UserRole.COMPLAINANT
            or not complainant.is_active
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Complainant not found or inactive",
            )
        complainant_id = complainant.id
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to create cases",
        )

    case = case_repository.create(
        db,
        case_number=_unique_case_number(db),
        title=data.title.strip(),
        description=data.description.strip(),
        accused_identifier=data.accused_identifier,
        incident_date=data.incident_date,
        complainant_id=complainant_id,
        status=CaseStatus.SUBMITTED,
        priority=CasePriority.MEDIUM,
    )
    audit_service.log_event(
        db,
        "case.create",
        user_id=user.id,
        resource_type="case",
        resource_id=str(case.id),
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
        details={"case_number": case.case_number},
    )
    db.commit()
    db.refresh(case)
    return case


def list_cases(
    db: Session,
    user: User,
    *,
    case_status: CaseStatus | None,
    priority: CasePriority | None,
    limit: int,
    offset: int,
) -> list[Case]:
    complainant_id = user.id if user.role == UserRole.COMPLAINANT else None
    investigator_id = user.id if user.role == UserRole.INVESTIGATOR else None
    return case_repository.list_cases(
        db,
        complainant_id=complainant_id,
        investigator_id=investigator_id,
        case_status=case_status,
        priority=priority,
        limit=limit,
        offset=offset,
    )


def _allowed_fields(user: User) -> set[str]:
    if user.role == UserRole.ADMIN:
        return COMPLAINANT_FIELDS | INVESTIGATOR_FIELDS
    if user.role == UserRole.INVESTIGATOR:
        return INVESTIGATOR_FIELDS
    return COMPLAINANT_FIELDS


def _apply_status_change(case: Case, new_status: CaseStatus, user: User) -> None:
    if new_status == case.status:
        return
    if user.role != UserRole.ADMIN and new_status not in ALLOWED_TRANSITIONS[case.status]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot change status from {case.status.value} to {new_status.value}",
        )
    case.status = new_status
    case.closed_at = (
        datetime.now(timezone.utc) if new_status == CaseStatus.CLOSED else None
    )


def update_case(
    db: Session, case_id: uuid.UUID, data: CaseUpdate, user: User, ctx: RequestContext
) -> Case:
    case = get_case_for_user(db, case_id, user)

    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update"
        )
    for field in NON_NULLABLE_FIELDS & changes.keys():
        if changes[field] is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{field} cannot be empty",
            )

    forbidden = set(changes) - _allowed_fields(user)
    if forbidden:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You are not allowed to change: {', '.join(sorted(forbidden))}",
        )
    if user.role == UserRole.COMPLAINANT and case.status != CaseStatus.SUBMITTED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A case can be edited only before the investigation starts",
        )

    changed_fields = sorted(changes)
    if "status" in changes:
        _apply_status_change(case, changes.pop("status"), user)
    for field, value in changes.items():
        setattr(case, field, value)

    audit_service.log_event(
        db,
        "case.update",
        user_id=user.id,
        resource_type="case",
        resource_id=str(case.id),
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
        details={"changed_fields": changed_fields},
    )
    db.commit()
    db.refresh(case)
    return case


def list_assignments(
    db: Session, case_id: uuid.UUID, user: User
) -> list[CaseAssignment]:
    case = get_case_for_user(db, case_id, user)
    return case_repository.list_assignments(db, case.id)


def assign_investigator(
    db: Session,
    case_id: uuid.UUID,
    investigator_id: uuid.UUID,
    admin: User,
    ctx: RequestContext,
) -> CaseAssignment:
    case = case_repository.get_by_id(db, case_id)
    if case is None:
        raise _not_found()
    if case.status == CaseStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot assign investigators to a closed case",
        )

    investigator = user_repository.get_by_id(db, investigator_id)
    if (
        investigator is None
        or investigator.role != UserRole.INVESTIGATOR
        or not investigator.is_active
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Investigator not found or inactive",
        )

    existing = case_repository.get_assignment(db, case.id, investigator.id)
    if existing is not None and existing.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This investigator is already assigned to the case",
        )

    if existing is not None:
        existing.is_active = True
        existing.assigned_by = admin.id
        existing.assigned_at = datetime.now(timezone.utc)
        assignment = existing
    else:
        assignment = case_repository.add_assignment(
            db,
            case_id=case.id,
            investigator_id=investigator.id,
            assigned_by=admin.id,
        )

    if case.status == CaseStatus.SUBMITTED:
        case.status = CaseStatus.UNDER_INVESTIGATION

    audit_service.log_event(
        db,
        "case.assign_investigator",
        user_id=admin.id,
        resource_type="case",
        resource_id=str(case.id),
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
        details={"investigator_id": str(investigator.id)},
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def unassign_investigator(
    db: Session,
    case_id: uuid.UUID,
    investigator_id: uuid.UUID,
    admin: User,
    ctx: RequestContext,
) -> None:
    assignment = case_repository.get_assignment(db, case_id, investigator_id)
    if assignment is None or not assignment.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found"
        )

    # Soft removal: the history of who worked on a case is kept
    assignment.is_active = False
    audit_service.log_event(
        db,
        "case.unassign_investigator",
        user_id=admin.id,
        resource_type="case",
        resource_id=str(case_id),
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
        details={"investigator_id": str(investigator_id)},
    )
    db.commit()


def can_access_case(db: Session, case: Case, user: User) -> bool:
    """Public wrapper so other services can reuse the case access rules."""
    return _can_access(db, case, user)    