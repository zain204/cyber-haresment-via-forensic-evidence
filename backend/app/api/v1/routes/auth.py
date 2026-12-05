from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.dependencies import DbSession, get_client_ip, get_user_agent
from app.schemas.auth import (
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


@router.post("/login", response_model=TokenResponse)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    request: Request,
    db: DbSession,
):
    # "username" holds the email (OAuth2 form standard)
    return auth_service.login(
        db,
        email=form.username,
        password=form.password,
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(data: RefreshRequest, request: Request, db: DbSession):
    return auth_service.refresh(
        db, data.refresh_token, get_client_ip(request), get_user_agent(request)
    )


@router.post("/logout", response_model=MessageResponse)
def logout(data: LogoutRequest, request: Request, db: DbSession):
    auth_service.logout(
        db, data.refresh_token, get_client_ip(request), get_user_agent(request)
    )
    return MessageResponse(message="Logged out successfully")