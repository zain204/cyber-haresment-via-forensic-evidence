from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator, model_validator

from app.core.constants import UserRole
from app.schemas.user import UserOut
from app.utils.validators import MAX_PASSWORD_BYTES, validate_password_strength


class AdminProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = Field(default=None, max_length=255)
    current_password: SecretStr | None = None
    new_password: SecretStr | None = None
    confirm_password: SecretStr | None = None

    @field_validator("full_name", "email", mode="before")
    @classmethod
    def normalize(cls, value, info):
        if isinstance(value, str):
            return value.strip().lower() if info.field_name == "email" else value.strip()
        return value

    @field_validator("current_password")
    @classmethod
    def validate_current_password(cls, value):
        if value is not None and not 0 < len(value.get_secret_value().encode()) <= MAX_PASSWORD_BYTES:
            raise ValueError("Enter a current password of up to 72 bytes")
        return value

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value):
        if value is not None:
            validate_password_strength(value.get_secret_value())
        return value

    @model_validator(mode="after")
    def validate_password_confirmation(self):
        if self.new_password != self.confirm_password:
            raise ValueError("New passwords must match")
        return self


class AdminProfileResult(BaseModel):
    reauthentication_required: bool
    user: UserOut | None = None


class UserAdminUpdate(BaseModel):
    is_active: bool | None = None
    role: UserRole | None = None

    @model_validator(mode="after")
    def require_a_change(self) -> "UserAdminUpdate":
        if self.is_active is None and self.role is None:
            raise ValueError("Provide is_active, role or both")
        return self


class StatsOut(BaseModel):
    generated_at: datetime
    users_by_role: dict[str, int]
    users_active: int
    users_inactive: int
    cases_by_status: dict[str, int]
    cases_by_priority: dict[str, int]
    evidence_total: int
    evidence_by_type: dict[str, int]
    evidence_by_platform: dict[str, int]
    evidence_by_integrity: dict[str, int]
    analysis_by_category: dict[str, int]
    analysis_by_severity: dict[str, int]
    reviews_by_decision: dict[str, int]
    reports_total: int
    ledger_records: int
    failed_logins_last_24h: int
