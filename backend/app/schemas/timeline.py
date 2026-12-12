import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

EventType = Literal[
    "case_created",
    "investigator_assigned",
    "evidence_uploaded",
    "message",
    "custody",
    "analysis",
    "review",
    "report_generated",
]
TimeSource = Literal["system", "content"]


class TimelineEvent(BaseModel):
    occurred_at: datetime
    event_type: EventType
    # "system": when it happened in this system; "content": time written inside the evidence
    time_source: TimeSource
    title: str
    description: str | None = None
    evidence_id: uuid.UUID | None = None
    evidence_number: str | None = None
    actor_id: uuid.UUID | None = None
    reference_id: uuid.UUID | None = None


class TimelineOut(BaseModel):
    case_id: uuid.UUID
    case_number: str
    total_events: int
    returned_events: int
    offset: int
    truncated: bool
    undated_message_count: int
    notes: list[str]
    events: list[TimelineEvent]