from fastapi import APIRouter, Query, status

from app.api.dependencies import (
    AdminUser,
    Ctx,
    CurrentUser,
    DbSession,
)
from app.schemas.user import UserCreate, UserOut
from app.services import user_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserOut)
def read_me(current_user: CurrentUser):
    return current_user


@router.get("", response_model=list[UserOut])
def list_users(
    admin: AdminUser,
    db: DbSession,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    return user_service.list_users(db, limit, offset)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, ctx: Ctx, admin: AdminUser, db: DbSession):
    return user_service.create_user(
        db,
        full_name=data.full_name,
        email=data.email,
        password=data.password,
        phone=data.phone,
        role=data.role,
        ctx=ctx,
        created_by=admin.id,
    )
