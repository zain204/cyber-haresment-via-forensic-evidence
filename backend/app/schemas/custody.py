import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.core.constants import CustodyAction


class ComplainantCustodyEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evidence_id: uuid.UUID
    action: CustodyAction
    description: None = None
    created_at: datetime


class CustodyEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evidence_id: uuid.UUID
    performed_by: uuid.UUID | None
    action: CustodyAction
    description: str | None
    ip_address: str | None
    created_at: datetime
