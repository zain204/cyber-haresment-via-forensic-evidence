import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.constants import UserRole
from app.utils.validators import validate_password_strength


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: EmailStr
    phone: str | None
    role: UserRole
    is_active: bool
    created_at: datetime


class UserCreate(BaseModel):
    """Used by admins to create investigators or other admins."""

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str
    phone: str | None = Field(default=None, max_length=30)
    role: UserRole

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return validate_password_strength(value)