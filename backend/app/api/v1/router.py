from fastapi import APIRouter

from app.api.v1.routes import (
    admin,
    analysis,
    auth,
    cases,
    evidence,
    reports,
    reviews,
    timeline,
    users,
    verification,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(cases.router)
api_router.include_router(evidence.router)
api_router.include_router(analysis.router)
api_router.include_router(reviews.router)
api_router.include_router(timeline.router)
api_router.include_router(reports.router)
api_router.include_router(verification.router)
api_router.include_router(admin.router)