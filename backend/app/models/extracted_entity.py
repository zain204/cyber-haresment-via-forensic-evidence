import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import EntityType
from app.core.database import Base
from app.models.mixins import CreatedAtMixin, UUIDMixin, enum_column

if TYPE_CHECKING:
    from app.models.evidence import Evidence


class ExtractedEntity(UUIDMixin, CreatedAtMixin, Base):
    __tablename__ = "extracted_entities"

    evidence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"), index=True
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("extracted_messages.id", ondelete="SET NULL")
    )
    entity_type: Mapped[EntityType] = enum_column(EntityType, index=True)
    value: Mapped[str] = mapped_column(String(500), index=True)

    evidence: Mapped["Evidence"] = relationship(back_populates="entities")