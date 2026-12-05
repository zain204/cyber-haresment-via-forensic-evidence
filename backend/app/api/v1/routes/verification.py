import uuid
from dataclasses import asdict

from fastapi import APIRouter

from app.api.dependencies import AdminOrInvestigator, DbSession
from app.schemas.verification import ChainVerificationOut, EvidenceAuthenticityOut
from app.services import blockchain_service, verification_service

router = APIRouter(prefix="/verification", tags=["Verification"])


@router.get("/ledger", response_model=ChainVerificationOut)
def verify_ledger(user: AdminOrInvestigator, db: DbSession):
    """Check that no ledger record was modified, removed or inserted."""
    return ChainVerificationOut(**asdict(blockchain_service.verify_chain(db)))


@router.get("/evidence/{evidence_id}", response_model=EvidenceAuthenticityOut)
def verify_evidence_authenticity(
    evidence_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession
):
    return verification_service.evidence_authenticity(db, evidence_id, user)