import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import HarassmentCategory, Language, Severity
from app.core.database import Base
from app.models.mixins import CreatedAtMixin, UUIDMixin, enum_column

if TYPE_CHECKING:
    from app.models.analysis_review import AnalysisReview
    from app.models.evidence import Evidence


class AnalysisResult(UUIDMixin, CreatedAtMixin, Base):
    __tablename__ = "analysis_results"

    evidence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("evidence.id", ondelete="RESTRICT"), index=True
    )
    language: Mapped[Language] = enum_column(Language, default=Language.UNKNOWN)
    category: Mapped[HarassmentCategory] = enum_column(HarassmentCategory, index=True)
    severity: Mapped[Severity] = enum_column(Severity, index=True)
    confidence: Mapped[float] = mapped_column(Float)
    ocr_text: Mapped[str | None] = mapped_column(Text)
    model_version: Mapped[str] = mapped_column(String(50))
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    evidence: Mapped["Evidence"] = relationship(back_populates="analysis_results")
    reviews: Mapped[list["AnalysisReview"]] = relationship(
        back_populates="analysis_result"
    )