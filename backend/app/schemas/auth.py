from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, SecretStr, field_validator, model_validator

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


class AdminSetupAvailability(BaseModel):
    state: Literal["available", "closed", "unconfigured"]


class AdminSetupRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150, pattern=r"\S")
    email: EmailStr
    password: SecretStr
    confirm_password: SecretStr
    setup_key: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: SecretStr) -> SecretStr:
        validate_password_strength(value.get_secret_value())
        return value

    @model_validator(mode="after")
    def check_confirmation(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords must match")
        if len(self.full_name.strip()) < 2:
            raise ValueError("Enter at least two characters for the full name")
        return self


class TokenResponse(AccessTokenResponse):
    refresh_token: str
    refresh_expires_at: datetime = Field(exclude=True)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=256)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=256)


class MessageResponse(BaseModel):
    message: str
