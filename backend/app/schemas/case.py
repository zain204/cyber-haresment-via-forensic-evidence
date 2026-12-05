import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.constants import CasePriority, CaseStatus


class CaseCreate(BaseModel):
    title: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=10, max_length=5000)
    accused_identifier: str | None = Field(default=None, max_length=255)
    incident_date: datetime | None = None
    complainant_id: uuid.UUID | None = None  # used only when an admin creates a case


class CaseUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=200)
    description: str | None = Field(default=None, min_length=10, max_length=5000)
    accused_identifier: str | None = Field(default=None, max_length=255)
    incident_date: datetime | None = None
    status: CaseStatus | None = None
    priority: CasePriority | None = None


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_number: str
    title: str
    description: str
    status: CaseStatus
    priority: CasePriority
    complainant_id: uuid.UUID
    accused_identifier: str | None
    incident_date: datetime | None
    closed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AssignmentCreate(BaseModel):
    investigator_id: uuid.UUID


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_id: uuid.UUID
    investigator_id: uuid.UUID
    assigned_by: uuid.UUID | None
    assigned_at: datetime
    is_active: bool