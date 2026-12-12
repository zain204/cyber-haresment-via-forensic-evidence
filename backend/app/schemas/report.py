import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.constants import ReportStatus
from app.schemas.verification import ChainVerificationOut


class ReportCreate(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=200)
    summary: str | None = Field(default=None, max_length=5000)
    include_messages: bool = True


class ReportOut(BaseModel):
    """The storage path is intentionally not exposed."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    report_number: str
    case_id: uuid.UUID
    generated_by: uuid.UUID
    title: str
    summary: str | None
    status: ReportStatus
    file_sha256: str | None
    created_at: datetime


class ReportVerification(BaseModel):
    report_id: uuid.UUID
    report_number: str
    verdict: Literal["authentic", "tampered", "ledger_compromised", "not_anchored"]
    file_matches_database: bool
    file_reason: str | None
    ledger_record_found: bool
    ledger_matches_file: bool
    chain: ChainVerificationOut
    checked_at: datetime