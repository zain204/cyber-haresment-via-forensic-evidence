import uuid

from fastapi import APIRouter, Response, status

from app.api.dependencies import AdminOrInvestigator, Ctx, DbSession
from app.schemas.report import ReportCreate, ReportOut, ReportVerification
from app.services import report_service

router = APIRouter(tags=["Reports"])


@router.post(
    "/cases/{case_id}/reports",
    response_model=ReportOut,
    status_code=status.HTTP_201_CREATED,
)
def generate_report(
    case_id: uuid.UUID,
    user: AdminOrInvestigator,
    db: DbSession,
    ctx: Ctx,
    data: ReportCreate | None = None,
):
    """Generate a PDF report. All fields are optional."""
    return report_service.generate_report(db, case_id, data or ReportCreate(), user, ctx)


@router.get("/cases/{case_id}/reports", response_model=list[ReportOut])
def list_reports(case_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession):
    return report_service.list_reports(db, case_id, user)


@router.get("/reports/{report_id}", response_model=ReportOut)
def get_report(report_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession):
    return report_service.get_report_for_user(db, report_id, user)


@router.get("/reports/{report_id}/download")
def download_report(report_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession, ctx: Ctx):
    report, data = report_service.download_report(db, report_id, user, ctx)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{report.report_number}.pdf"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.get("/reports/{report_id}/verify", response_model=ReportVerification)
def verify_report(report_id: uuid.UUID, user: AdminOrInvestigator, db: DbSession):
    return report_service.verify_report(db, report_id, user)