import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import CasePriority, CaseStatus
from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDMixin, enum_column

if TYPE_CHECKING:
    from app.models.case_assignment import CaseAssignment
    from app.models.evidence import Evidence
    from app.models.user import User


class Case(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "cases"

    case_number: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[CaseStatus] = enum_column(
        CaseStatus, default=CaseStatus.SUBMITTED, index=True
    )
    priority: Mapped[CasePriority] = enum_column(
        CasePriority, default=CasePriority.MEDIUM
    )
    complainant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    accused_identifier: Mapped[str | None] = mapped_column(String(255))
    incident_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    complainant: Mapped["User"] = relationship(foreign_keys=[complainant_id])
    assignments: Mapped[list["CaseAssignment"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    evidence_items: Mapped[list["Evidence"]] = relationship(back_populates="case")