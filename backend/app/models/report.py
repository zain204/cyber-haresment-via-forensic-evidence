import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import ReportStatus
from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDMixin, enum_column


class Report(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "reports"

    report_number: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cases.id", ondelete="RESTRICT"), index=True
    )
    generated_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ReportStatus] = enum_column(ReportStatus, default=ReportStatus.DRAFT)
    file_path: Mapped[str | None] = mapped_column(String(500))
    file_sha256: Mapped[str | None] = mapped_column(String(64))