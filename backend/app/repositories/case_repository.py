import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import CasePriority, CaseStatus
from app.models.case import Case
from app.models.case_assignment import CaseAssignment


def get_by_id(db: Session, case_id: uuid.UUID) -> Case | None:
    return db.get(Case, case_id)


def get_by_number(db: Session, case_number: str) -> Case | None:
    return db.scalar(select(Case).where(Case.case_number == case_number))


def create(db: Session, **fields) -> Case:
    case = Case(**fields)
    db.add(case)
    db.flush()
    return case


def list_cases(
    db: Session,
    *,
    complainant_id: uuid.UUID | None = None,
    investigator_id: uuid.UUID | None = None,
    case_status: CaseStatus | None = None,
    priority: CasePriority | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Case]:
    stmt = select(Case)
    if complainant_id is not None:
        stmt = stmt.where(Case.complainant_id == complainant_id)
    if investigator_id is not None:
        stmt = stmt.join(CaseAssignment, CaseAssignment.case_id == Case.id).where(
            CaseAssignment.investigator_id == investigator_id,
            CaseAssignment.is_active.is_(True),
        )
    if case_status is not None:
        stmt = stmt.where(Case.status == case_status)
    if priority is not None:
        stmt = stmt.where(Case.priority == priority)
    stmt = stmt.order_by(Case.created_at.desc()).limit(limit).offset(offset)
    return list(db.scalars(stmt))


def get_assignment(
    db: Session, case_id: uuid.UUID, investigator_id: uuid.UUID
) -> CaseAssignment | None:
    return db.scalar(
        select(CaseAssignment).where(
            CaseAssignment.case_id == case_id,
            CaseAssignment.investigator_id == investigator_id,
        )
    )


def has_active_assignment(
    db: Session, case_id: uuid.UUID, investigator_id: uuid.UUID
) -> bool:
    assignment = get_assignment(db, case_id, investigator_id)
    return assignment is not None and assignment.is_active


def list_assignments(db: Session, case_id: uuid.UUID) -> list[CaseAssignment]:
    stmt = (
        select(CaseAssignment)
        .where(CaseAssignment.case_id == case_id)
        .order_by(CaseAssignment.assigned_at)
    )
    return list(db.scalars(stmt))


def add_assignment(db: Session, **fields) -> CaseAssignment:
    assignment = CaseAssignment(**fields)
    db.add(assignment)
    db.flush()
    return assignment