from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api import browser_session
from app.api.dependencies import DbSession, get_client_ip, get_user_agent
from app.core.constants import UserRole
from app.schemas.auth import (
    AccessTokenResponse,
    AdminSetupAvailability,
    AdminSetupRequest,
    LogoutRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.user import UserOut
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, request: Request, db: DbSession):
    return auth_service.register(
        db, data, get_client_ip(request), get_user_agent(request)
    )


@router.get("/admin-setup", response_model=AdminSetupAvailability)
def admin_setup_availability(response: Response, db: DbSession):
    response.headers["Cache-Control"] = "no-store"
    return auth_service.admin_setup_availability(db)


@router.post("/admin-setup", status_code=status.HTTP_201_CREATED, response_model=MessageResponse)
def register_admin(data: AdminSetupRequest, request: Request, response: Response, db: DbSession):
    browser_session.is_browser_session(request)
    auth_service.register_admin(db, data, get_client_ip(request), get_user_agent(request))
    response.headers["Cache-Control"] = "no-store"
    return MessageResponse(message="Administrator account created. Sign in to continue.")


@router.post("/login", response_model=TokenResponse | AccessTokenResponse)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    request: Request,
    response: Response,
    db: DbSession,
    portal: Annotated[UserRole | None, Form()] = None,
):
    # "username" holds the email (OAuth2 form standard)
    browser = browser_session.is_browser_session(request)
    tokens = auth_service.login(
        db,
        email=form.username,
        password=form.password,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        previous_browser_token=browser_session.browser_refresh_token(request) if browser else None,
        expected_role=portal,
    )
    return browser_session.set_browser_session(response, tokens) if browser else tokens


@router.post("/refresh", response_model=TokenResponse | AccessTokenResponse)
def refresh(request: Request, response: Response, db: DbSession, data: RefreshRequest | None = None):
    browser = browser_session.is_browser_session(request)
    if browser:
        token = browser_session.browser_refresh_token(request)
    elif data is not None:
        token = data.refresh_token
    else:
        raise HTTPException(status_code=422, detail="Refresh token is required")
    if token is None:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")
    tokens = auth_service.refresh(
        db, token, get_client_ip(request), get_user_agent(request)
    )
    return browser_session.set_browser_session(response, tokens) if browser else tokens


@router.post("/logout", response_model=MessageResponse)
def logout(request: Request, response: Response, db: DbSession, data: LogoutRequest | None = None):
    browser = browser_session.is_browser_session(request)
    if browser:
        token = browser_session.browser_refresh_token(request)
    elif data is not None:
        token = data.refresh_token
    else:
        raise HTTPException(status_code=422, detail="Refresh token is required")
    if token is not None:
        auth_service.logout(db, token, get_client_ip(request), get_user_agent(request))
    if browser:
        browser_session.clear_browser_session(response)
    return MessageResponse(message="Logged out successfully")
