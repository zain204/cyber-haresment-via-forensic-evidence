import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.report import Report


def get_by_id(db: Session, report_id: uuid.UUID) -> Report | None:
    return db.get(Report, report_id)


def get_by_number(db: Session, report_number: str) -> Report | None:
    return db.scalar(select(Report).where(Report.report_number == report_number))


def create(db: Session, **fields) -> Report:
    report = Report(**fields)
    db.add(report)
    db.flush()
    return report


def list_for_case(db: Session, case_id: uuid.UUID) -> list[Report]:
    stmt = select(Report).where(Report.case_id == case_id).order_by(Report.created_at.desc())
    return list(db.scalars(stmt))