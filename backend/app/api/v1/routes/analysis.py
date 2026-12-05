import uuid

from fastapi import APIRouter, status

from app.api.dependencies import AdminOrInvestigator, Ctx, DbSession
from app.schemas.analysis import AnalysisResultOut, ProcessResult
from app.services import analysis_service

router = APIRouter(tags=["Analysis"])


@router.post(
    "/evidence/{evidence_id}/analyze",
    response_model=AnalysisResultOut,
    status_code=status.HTTP_201_CREATED,
)
def analyze_evidence(
    evidence_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession, ctx: Ctx
):
    """Run OCR (screenshots) or use the parsed messages, then classify with the AI service."""
    result = analysis_service.analyze_evidence(db, evidence_id, user, ctx)
    return analysis_service.to_out(result)


@router.post("/evidence/{evidence_id}/process", response_model=ProcessResult)
def process_evidence(
    evidence_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession, ctx: Ctx
):
    """Parse and analyze in one step."""
    return analysis_service.process_evidence(db, evidence_id, user, ctx)


@router.get("/evidence/{evidence_id}/analysis", response_model=list[AnalysisResultOut])
def list_analysis(evidence_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession):
    return analysis_service.list_analysis(db, evidence_id, user)


@router.get("/analysis/{analysis_id}", response_model=AnalysisResultOut)
def get_analysis(analysis_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession):
    return analysis_service.get_analysis(db, analysis_id, user)