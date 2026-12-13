import uuid
from datetime import datetime
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Query, Response, UploadFile, status

from app.api.dependencies import AdminOrInvestigator, Ctx, CurrentUser, DbSession
from app.core.constants import EntityType, SourcePlatform, UserRole
from app.schemas.custody import ComplainantCustodyEntryOut, CustodyEntryOut
from app.schemas.evidence import (
    EvidenceOut,
    ExtractedEntityOut,
    ExtractedMessageOut,
    ParseResult,
    VerifyResult,
)
from app.services import evidence_service, parsing_service

router = APIRouter(tags=["Evidence"])


@router.post(
    "/cases/{case_id}/evidence",
    response_model=EvidenceOut,
    status_code=status.HTTP_201_CREATED,
)
def upload_evidence(
    case_id: uuid.UUID,
    file: Annotated[UploadFile, File(description="Screenshot, email, chat export or PDF")],
    source_platform: Annotated[SourcePlatform, Form()],
    user: CurrentUser,
    db: DbSession,
    ctx: Ctx,
    sender_identifier: Annotated[str | None, Form(max_length=255)] = None,
    original_timestamp: Annotated[datetime | None, Form()] = None,
    description: Annotated[str | None, Form(max_length=2000)] = None,
):
    return evidence_service.upload_evidence(
        db,
        case_id,
        file,
        source_platform=source_platform,
        sender_identifier=sender_identifier,
        original_timestamp=original_timestamp,
        description=description,
        user=user,
        ctx=ctx,
    )


@router.get("/cases/{case_id}/evidence", response_model=list[EvidenceOut])
def list_case_evidence(case_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return evidence_service.list_evidence(db, case_id, user)


@router.get("/evidence/{evidence_id}", response_model=EvidenceOut)
def get_evidence(evidence_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return evidence_service.get_evidence_for_user(db, evidence_id, user)


@router.get(
    "/evidence/{evidence_id}/custody",
    response_model=list[CustodyEntryOut] | list[ComplainantCustodyEntryOut],
)
def get_custody_log(evidence_id: uuid.UUID, user: CurrentUser, db: DbSession):
    entries = evidence_service.list_custody(db, evidence_id, user)
    if user.role == UserRole.COMPLAINANT:
        return [
            ComplainantCustodyEntryOut(
                id=entry.id, evidence_id=entry.evidence_id, action=entry.action, created_at=entry.created_at,
            )
            for entry in entries
        ]
    return [CustodyEntryOut.model_validate(entry) for entry in entries]


@router.get("/evidence/{evidence_id}/download")
def download_evidence(
    evidence_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession, ctx: Ctx
):
    evidence, data = evidence_service.download_evidence(db, evidence_id, user, ctx)
    return Response(
        content=data,
        media_type=evidence.mime_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(evidence.original_filename)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.post("/evidence/{evidence_id}/verify", response_model=VerifyResult)
def verify_evidence(
    evidence_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession, ctx: Ctx
):
    evidence, check = evidence_service.verify_evidence(db, evidence_id, user, ctx)
    return VerifyResult(
        evidence_id=evidence.id,
        evidence_number=evidence.evidence_number,
        matches=check.matches,
        integrity_status=evidence.integrity_status,
        stored_hash=check.stored_hash,
        computed_hash=check.computed_hash,
        reason=check.reason,
        verified_at=evidence.last_verified_at,
    )


@router.post("/evidence/{evidence_id}/parse", response_model=ParseResult)
def parse_evidence(
    evidence_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession, ctx: Ctx
):
    """Extract messages, entities and metadata. Safe to run again: results are replaced."""
    return parsing_service.parse_evidence(db, evidence_id, user, ctx)


@router.get("/evidence/{evidence_id}/messages", response_model=list[ExtractedMessageOut])
def list_messages(
    evidence_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    return parsing_service.list_messages(db, evidence_id, user, limit, offset)


@router.get("/evidence/{evidence_id}/entities", response_model=list[ExtractedEntityOut])
def list_entities(
    evidence_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    entity_type: EntityType | None = None,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    return parsing_service.list_entities(db, evidence_id, user, entity_type, limit, offset)
