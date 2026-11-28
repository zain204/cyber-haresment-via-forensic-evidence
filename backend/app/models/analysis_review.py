import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import HarassmentCategory, ReviewDecision, Severity
from app.core.database import Base
from app.models.mixins import CreatedAtMixin, UUIDMixin, enum_column

if TYPE_CHECKING:
    from app.models.analysis_result import AnalysisResult


class AnalysisReview(UUIDMixin, CreatedAtMixin, Base):
    """Human review of an AI result (human-in-the-loop)."""

    __tablename__ = "analysis_reviews"

    analysis_result_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_results.id", ondelete="CASCADE"), index=True
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    decision: Mapped[ReviewDecision] = enum_column(ReviewDecision)
    final_category: Mapped[HarassmentCategory | None] = enum_column(HarassmentCategory)
    final_severity: Mapped[Severity | None] = enum_column(Severity)
    comments: Mapped[str | None] = mapped_column(Text)

    analysis_result: Mapped["AnalysisResult"] = relationship(back_populates="reviews")