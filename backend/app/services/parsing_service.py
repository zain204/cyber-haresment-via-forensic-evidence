import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.constants import CustodyAction, EntityType
from app.models.evidence import Evidence
from app.models.extracted_entity import ExtractedEntity
from app.models.extracted_message import ExtractedMessage
from app.models.user import User
from app.repositories import extraction_repository
from app.schemas.common import RequestContext
from app.schemas.evidence import ParseResult
from app.services import (
    audit_service,
    chat_parser_service,
    custody_service,
    email_parser_service,
    entity_service,
    evidence_service,
    header_analysis_service,
    integrity_service,
    metadata_service,
)
from app.services.entity_service import FoundEntity
from app.services.parser_types import ParsingError

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}

# (message rows, entity rows, extra metadata, warnings)
BuildResult = tuple[list[dict], list[dict], dict[str, Any], list[str]]


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _entity_row(evidence_id: uuid.UUID, found: FoundEntity, message_id: uuid.UUID | None) -> dict:
    return {
        "evidence_id": evidence_id,
        "message_id": message_id,
        "entity_type": found.entity_type,
        "value": found.value[:500],
    }


def _parser_kind(evidence: Evidence) -> str:
    extension = PurePosixPath(evidence.original_filename.lower()).suffix
    if extension == ".eml":
        return "email"
    if extension in (".txt", ".zip"):
        return "whatsapp_chat"
    if extension in IMAGE_EXTENSIONS:
        return "image"
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Parsing is not supported yet for '{extension}' files",
    )


def _build_chat(evidence: Evidence, data: bytes) -> BuildResult:
    is_zip = PurePosixPath(evidence.original_filename.lower()).suffix == ".zip"
    parsed = chat_parser_service.parse_chat(data, is_zip=is_zip)

    message_rows: list[dict] = []
    entity_rows: list[dict] = []
    for message in parsed.messages:
        message_id = uuid.uuid4()
        message_rows.append(
            {
                "id": message_id,
                "evidence_id": evidence.id,
                "sequence_no": message.sequence_no,
                "sender": message.sender[:255] if message.sender else None,
                "message_text": message.text,
                "sent_at": message.sent_at,
                "extraction_method": message.method,
            }
        )
        for found in entity_service.extract_entities(message.text):
            entity_rows.append(_entity_row(evidence.id, found, message_id))

    # Unsaved contacts appear as phone numbers in the sender field
    for participant in parsed.participants:
        for found in entity_service.extract_entities(participant):
            if found.entity_type == EntityType.PHONE:
                entity_rows.append(_entity_row(evidence.id, found, None))

    warnings = [
        f"Chat timestamps carry no timezone; {parsed.timezone_name} was assumed."
    ]
    if parsed.date_order_assumed:
        warnings.append(
            "The day/month order could not be determined from the chat; DD/MM was assumed."
        )

    summary = {
        "message_count": len(parsed.messages),
        "system_message_count": parsed.system_message_count,
        "participants": parsed.participants,
        "first_message_at": _iso(parsed.first_message_at),
        "last_message_at": _iso(parsed.last_message_at),
        "date_order": parsed.date_order,
        "date_order_assumed": parsed.date_order_assumed,
        "timezone_assumed": parsed.timezone_name,
        "source_file": parsed.source_file,
    }
    return message_rows, entity_rows, {"summary": summary}, warnings


def _build_email(evidence: Evidence, data: bytes) -> BuildResult:
    parsed = email_parser_service.parse_email(data)
    analysis = header_analysis_service.analyze_headers(data)

    message_id = uuid.uuid4()
    sender = (parsed.from_address or parsed.from_display or "")[:255] or None
    text = f"Subject: {parsed.subject}\n\n{parsed.body_text}".strip() or "(empty message)"
    message_rows = [
        {
            "id": message_id,
            "evidence_id": evidence.id,
            "sequence_no": 1,
            "sender": sender,
            "message_text": text,
            "sent_at": parsed.sent_at,
            "extraction_method": "eml_parser",
        }
    ]

    found_entities: dict[tuple[EntityType, str], FoundEntity] = {}
    for found in entity_service.extract_entities(text):
        found_entities.setdefault((found.entity_type, found.value.lower()), found)
    for address in [parsed.from_address, *parsed.reply_to]:
        if address:
            found_entities.setdefault(
                (EntityType.EMAIL, address.lower()), FoundEntity(EntityType.EMAIL, address)
            )
    entity_rows = [_entity_row(evidence.id, found, message_id) for found in found_entities.values()]

    summary = {
        "from": parsed.from_address,
        "from_display": parsed.from_display,
        "to": parsed.to_addresses,
        "cc": parsed.cc_addresses,
        "reply_to": parsed.reply_to,
        "subject": parsed.subject,
        "sent_at": _iso(parsed.sent_at),
        "message_id": parsed.message_id,
        "attachments": [
            {"filename": a.filename, "content_type": a.content_type, "size": a.size}
            for a in parsed.attachments
        ],
    }
    return message_rows, entity_rows, {"summary": summary, "header_analysis": analysis}, []


def _build_image(evidence: Evidence, data: bytes) -> BuildResult:
    info = metadata_service.extract_image_metadata(data)
    warnings = ["Text inside screenshots is extracted in the AI step (OCR)."]
    return [], [], {"summary": info}, warnings


_BUILDERS = {
    "whatsapp_chat": _build_chat,
    "email": _build_email,
    "image": _build_image,
}


def parse_evidence(
    db: Session, evidence_id: uuid.UUID, user: User, ctx: RequestContext
) -> ParseResult:
    evidence = evidence_service.get_evidence_for_user(db, evidence_id, user)
    kind = _parser_kind(evidence)

    # Never parse a file that failed its integrity check
    check = integrity_service.check_evidence(evidence)
    if not check.matches or check.data is None:
        integrity_service.record_result(db, evidence, check, user, ctx, trigger="parse")
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Integrity check failed: this evidence may have been modified, so it was not parsed",
        )

    try:
        message_rows, entity_rows, details, warnings = _BUILDERS[kind](evidence, check.data)
    except ParsingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    extraction_repository.replace_for_evidence(db, evidence.id, message_rows, entity_rows)

    parsed_at = datetime.now(timezone.utc)
    evidence.parsed_metadata = {"parser": kind, "parsed_at": parsed_at.isoformat(), **details}
    counts = Counter(row["entity_type"].value for row in entity_rows)

    custody_service.record(
        db,
        evidence_id=evidence.id,
        performed_by=user.id,
        action=CustodyAction.ANALYZED,
        description=(
            f"Parsed with '{kind}' parser: {len(message_rows)} message(s), "
            f"{len(entity_rows)} entity record(s)"
        ),
        ip_address=ctx.ip_address,
    )
    audit_service.log_event(
        db,
        "evidence.parse",
        user_id=user.id,
        resource_type="evidence",
        resource_id=str(evidence.id),
        ip_address=ctx.ip_address,
        user_agent=ctx.user_agent,
        details={"parser": kind, "messages": len(message_rows), "entities": len(entity_rows)},
    )
    db.commit()
    db.refresh(evidence)

    return ParseResult(
        evidence_id=evidence.id,
        evidence_number=evidence.evidence_number,
        parser=kind,
        message_count=len(message_rows),
        entity_count=len(entity_rows),
        entities_by_type=dict(counts),
        warnings=warnings,
        parsed_at=parsed_at,
    )


def list_messages(
    db: Session, evidence_id: uuid.UUID, user: User, limit: int, offset: int
) -> list[ExtractedMessage]:
    evidence = evidence_service.get_evidence_for_user(db, evidence_id, user)
    return extraction_repository.list_messages(db, evidence.id, limit, offset)


def list_entities(
    db: Session,
    evidence_id: uuid.UUID,
    user: User,
    entity_type: EntityType | None,
    limit: int,
    offset: int,
) -> list[ExtractedEntity]:
    evidence = evidence_service.get_evidence_for_user(db, evidence_id, user)
    return extraction_repository.list_entities(db, evidence.id, entity_type, limit, offset)