import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.core.constants import (
    EntityType,
    EvidenceStatus,
    EvidenceType,
    IntegrityStatus,
    SourcePlatform,
)


class EvidenceOut(BaseModel):
    """Storage path and stored filename are intentionally not exposed."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evidence_number: str
    case_id: uuid.UUID
    uploaded_by: uuid.UUID
    original_filename: str
    file_size: int
    mime_type: str
    evidence_type: EvidenceType
    source_platform: SourcePlatform
    sender_identifier: str | None
    original_timestamp: datetime | None
    description: str | None
    sha256_hash: str
    is_encrypted: bool
    status: EvidenceStatus
    integrity_status: IntegrityStatus
    last_verified_at: datetime | None
    parsed_metadata: dict[str, Any] | None
    created_at: datetime


class VerifyResult(BaseModel):
    evidence_id: uuid.UUID
    evidence_number: str
    matches: bool
    integrity_status: IntegrityStatus
    stored_hash: str
    computed_hash: str | None
    reason: str | None
    verified_at: datetime | None


class ExtractedMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evidence_id: uuid.UUID
    sequence_no: int
    sender: str | None
    message_text: str
    sent_at: datetime | None
    extraction_method: str


class ExtractedEntityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evidence_id: uuid.UUID
    message_id: uuid.UUID | None
    entity_type: EntityType
    value: str


class ParseResult(BaseModel):
    evidence_id: uuid.UUID
    evidence_number: str
    parser: str
    message_count: int
    entity_count: int
    entities_by_type: dict[str, int]
    warnings: list[str]
    parsed_at: datetime