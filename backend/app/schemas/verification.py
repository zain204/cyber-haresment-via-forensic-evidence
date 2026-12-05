import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.core.constants import LedgerEventType, LedgerType


class LedgerRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: LedgerEventType
    ledger_type: LedgerType
    data_hash: str
    previous_hash: str | None
    record_hash: str
    tx_hash: str | None
    block_number: int | None
    custody_entry_id: uuid.UUID | None
    created_at: datetime


class ChainVerificationOut(BaseModel):
    valid: bool
    total_records: int
    verified_records: int
    head_hash: str | None
    broken_at_record_id: uuid.UUID | None
    reason: str | None


class EvidenceAuthenticityOut(BaseModel):
    evidence_id: uuid.UUID
    evidence_number: str
    verdict: Literal["authentic", "tampered", "ledger_compromised", "not_anchored"]
    file_matches_database: bool
    file_reason: str | None
    ledger_record_found: bool
    ledger_matches_file: bool
    chain: ChainVerificationOut
    ledger_records: list[LedgerRecordOut]
    checked_at: datetime