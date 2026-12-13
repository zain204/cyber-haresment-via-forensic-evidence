import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, Response

from app.api import browser_session
from app.api.dependencies import AdminUser, Ctx, DbSession
from app.schemas.admin import AdminProfileResult, AdminProfileUpdate, StatsOut, UserAdminUpdate
from app.schemas.audit import AuditLogPage, LoginAttemptPage
from app.schemas.user import UserOut
from app.services import admin_service

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.patch("/profile", response_model=AdminProfileResult)
def update_own_profile(data: AdminProfileUpdate, request: Request, response: Response, admin: AdminUser, db: DbSession):
    browser = browser_session.is_browser_session(request)
    if not browser and request.headers.get("origin") is not None:
        raise HTTPException(status_code=403, detail="Browser profile request is not allowed")
    result = admin_service.update_own_profile(
        db, admin.id, request.state.auth_session_id, data, request.state.request_id,
    )
    if result.reauthentication_required and browser:
        browser_session.clear_browser_session(response)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.get("/stats", response_model=StatsOut)
def get_stats(admin: AdminUser, db: DbSession):
    return admin_service.get_stats(db)


@router.get("/audit-logs", response_model=AuditLogPage)
def list_audit_logs(
    admin: AdminUser,
    db: DbSession,
    user_id: uuid.UUID | None = None,
    action: str | None = Query(default=None, max_length=100),
    action_prefix: str | None = Query(default=None, max_length=100, description="For example 'auth.'"),
    resource_type: str | None = Query(default=None, max_length=50),
    resource_id: str | None = Query(default=None, max_length=64),
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    return admin_service.list_audit_logs(
        db,
        user_id=user_id,
        action=action,
        action_prefix=action_prefix,
        resource_type=resource_type,
        resource_id=resource_id,
        created_from=date_from,
        created_to=date_to,
        limit=limit,
        offset=offset,
    )


@router.get("/audit-logs/actions", response_model=list[str])
def list_audit_actions(admin: AdminUser, db: DbSession):
    """All action names that appear in the audit log (useful for filter drop-downs)."""
    return admin_service.list_audit_actions(db)


@router.get("/login-attempts", response_model=LoginAttemptPage)
def list_login_attempts(
    admin: AdminUser,
    db: DbSession,
    email: str | None = Query(default=None, max_length=255),
    ip_address: str | None = Query(default=None, max_length=45),
    success: bool | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    return admin_service.list_login_attempts(
        db,
        email=email,
        ip_address=ip_address,
        success=success,
        created_from=date_from,
        created_to=date_to,
        limit=limit,
        offset=offset,
    )


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID,
    data: UserAdminUpdate,
    admin: AdminUser,
    db: DbSession,
    ctx: Ctx,
):
    """Activate or deactivate a user, or change the role. Admins cannot edit themselves."""
    return admin_service.update_user(db, user_id, data, admin, ctx)
