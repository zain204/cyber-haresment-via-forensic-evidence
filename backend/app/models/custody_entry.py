import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import CustodyAction
from app.core.database import Base
from app.models.mixins import CreatedAtMixin, UUIDMixin, enum_column

if TYPE_CHECKING:
    from app.models.evidence import Evidence


class CustodyEntry(UUIDMixin, CreatedAtMixin, Base):
    """Chain of custody log. Rows are append-only (never updated or deleted)."""

    __tablename__ = "custody_entries"

    evidence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("evidence.id", ondelete="RESTRICT"), index=True
    )
    performed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    action: Mapped[CustodyAction] = enum_column(CustodyAction, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    ip_address: Mapped[str | None] = mapped_column(String(45))

    evidence: Mapped["Evidence"] = relationship(back_populates="custody_entries")