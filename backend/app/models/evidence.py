import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import (
    EvidenceStatus,
    EvidenceType,
    IntegrityStatus,
    SourcePlatform,
)
from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDMixin, enum_column

if TYPE_CHECKING:
    from app.models.analysis_result import AnalysisResult
    from app.models.case import Case
    from app.models.custody_entry import CustodyEntry
    from app.models.extracted_entity import ExtractedEntity
    from app.models.extracted_message import ExtractedMessage


class Evidence(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "evidence"

    evidence_number: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cases.id", ondelete="RESTRICT"), index=True
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )

    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True)
    storage_path: Mapped[str] = mapped_column(String(500))
    file_size: Mapped[int] = mapped_column(BigInteger)
    mime_type: Mapped[str] = mapped_column(String(100))

    evidence_type: Mapped[EvidenceType] = enum_column(EvidenceType)
    source_platform: Mapped[SourcePlatform] = enum_column(SourcePlatform)
    sender_identifier: Mapped[str | None] = mapped_column(String(255))
    original_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    description: Mapped[str | None] = mapped_column(Text)

    sha256_hash: Mapped[str] = mapped_column(String(64), index=True)
    is_encrypted: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[EvidenceStatus] = enum_column(
        EvidenceStatus, default=EvidenceStatus.UPLOADED
    )
    integrity_status: Mapped[IntegrityStatus] = enum_column(
        IntegrityStatus, default=IntegrityStatus.UNVERIFIED
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Result of the parsing step (summary, header analysis, image metadata)
    parsed_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    case: Mapped["Case"] = relationship(back_populates="evidence_items")
    messages: Mapped[list["ExtractedMessage"]] = relationship(
        back_populates="evidence",
        cascade="all, delete-orphan",
        order_by="ExtractedMessage.sequence_no",
    )
    entities: Mapped[list["ExtractedEntity"]] = relationship(
        back_populates="evidence", cascade="all, delete-orphan"
    )
    custody_entries: Mapped[list["CustodyEntry"]] = relationship(
        back_populates="evidence"
    )
    analysis_results: Mapped[list["AnalysisResult"]] = relationship(
        back_populates="evidence"
    )