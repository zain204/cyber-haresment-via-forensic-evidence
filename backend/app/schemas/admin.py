from datetime import datetime

from pydantic import BaseModel, model_validator

from app.core.constants import UserRole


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