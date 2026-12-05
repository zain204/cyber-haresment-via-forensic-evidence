import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.constants import HarassmentCategory, ReviewDecision, Severity


class ReviewCreate(BaseModel):
    decision: ReviewDecision
    final_category: HarassmentCategory | None = None
    final_severity: Severity | None = None
    comments: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def check_rules(self) -> "ReviewCreate":
        has_final = self.final_category is not None or self.final_severity is not None
        comment = (self.comments or "").strip()

        if self.decision == ReviewDecision.MODIFIED and not has_final:
            raise ValueError("A modified review needs a final_category or a final_severity")
        if self.decision == ReviewDecision.CONFIRMED and has_final:
            raise ValueError("A confirmed review cannot change values; use 'modified' instead")
        if self.decision == ReviewDecision.REJECTED:
            if has_final:
                raise ValueError("A rejected review cannot include final values")
            if len(comment) < 5:
                raise ValueError("A rejected review needs a comment explaining why")
        return self


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_result_id: uuid.UUID
    reviewer_id: uuid.UUID
    decision: ReviewDecision
    final_category: HarassmentCategory | None
    final_severity: Severity | None
    comments: str | None
    created_at: datetime