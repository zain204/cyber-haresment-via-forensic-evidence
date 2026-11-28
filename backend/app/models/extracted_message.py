import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import CreatedAtMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.evidence import Evidence


class ExtractedMessage(UUIDMixin, CreatedAtMixin, Base):
    __tablename__ = "extracted_messages"
    __table_args__ = (
        UniqueConstraint("evidence_id", "sequence_no", name="uq_evidence_sequence"),
    )

    evidence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"), index=True
    )
    sequence_no: Mapped[int] = mapped_column(Integer)
    sender: Mapped[str | None] = mapped_column(String(255))
    message_text: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extraction_method: Mapped[str] = mapped_column(String(30), default="parser")

    evidence: Mapped["Evidence"] = relationship(back_populates="messages")