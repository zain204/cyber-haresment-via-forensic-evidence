import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from app.core.constants import HarassmentCategory, Language, Severity
from app.schemas.evidence import ParseResult
from app.schemas.review import ReviewOut

ReviewStatus = Literal["pending", "confirmed", "modified", "rejected"]


class AnalysisResultOut(BaseModel):
    id: uuid.UUID
    evidence_id: uuid.UUID
    language: Language
    category: HarassmentCategory
    severity: Severity
    confidence: float
    ocr_text: str | None
    model_version: str
    details: dict[str, Any] | None
    created_at: datetime

    # Result after human review: this is what reports should use
    review_status: ReviewStatus
    effective_category: HarassmentCategory | None
    effective_severity: Severity | None
    reviews: list[ReviewOut]


class ProcessResult(BaseModel):
    parse: ParseResult
    analysis: AnalysisResultOut