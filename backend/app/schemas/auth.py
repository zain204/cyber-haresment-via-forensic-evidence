from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.utils.validators import validate_password_strength


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return validate_password_strength(value)


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenResponse(AccessTokenResponse):
    refresh_token: str
    refresh_expires_at: datetime = Field(exclude=True)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=256)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=256)


class MessageResponse(BaseModel):
    message: str
