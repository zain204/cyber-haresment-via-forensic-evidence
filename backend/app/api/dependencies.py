import uuid
from datetime import datetime, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.constants import UserRole
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User
from app.repositories import auth_repository, user_repository
from app.schemas.common import RequestContext

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

DbSession = Annotated[Session, Depends(get_db)]


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], db: DbSession, request: Request,
) -> User:
    try:
        payload = decode_access_token(token)
        if payload.get("type") != "access":
            raise _unauthorized()
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"])
    except (jwt.InvalidTokenError, KeyError, ValueError, TypeError, AttributeError):
        raise _unauthorized() from None

    user = user_repository.get_by_id(db, user_id)
    now = datetime.now(timezone.utc)
    if user is None or not user.is_active or not auth_repository.is_session_active(db, session_id, user_id, now):
        raise _unauthorized()
    if user.role == UserRole.ADMIN and (
        user_repository.administrator_count(db) != 1 or auth_repository.active_session_count(db, user_id, now) != 1
    ):
        raise _unauthorized()
    request.state.auth_session_id = session_id
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*allowed_roles: UserRole):
    def checker(current_user: CurrentUser) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return current_user

    return checker


AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]
ComplainantOrAdmin = Annotated[
    User, Depends(require_role(UserRole.COMPLAINANT, UserRole.ADMIN))
]
AdminOrInvestigator = Annotated[
    User, Depends(require_role(UserRole.ADMIN, UserRole.INVESTIGATOR))
]


def get_client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def get_user_agent(request: Request) -> str | None:
    value = request.headers.get("user-agent")
    return value[:255] if value else None


def get_request_context(request: Request) -> RequestContext:
    return RequestContext(
        ip_address=get_client_ip(request), user_agent=get_user_agent(request)
    )


Ctx = Annotated[RequestContext, Depends(get_request_context)]
