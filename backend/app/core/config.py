import re
from urllib.parse import urlsplit

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "Cyber Harassment Forensic System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str

    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ENCRYPTION_KEY: str

    MAX_FAILED_LOGINS: int = 5
    LOCKOUT_MINUTES: int = 15

    # Rate limiting (per client IP, per minute)
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_PER_MINUTE: int = 300
    RATE_LIMIT_LOGIN_PER_MINUTE: int = 10
    RATE_LIMIT_REGISTER_PER_MINUTE: int = 5

    MAX_UPLOAD_MB: int = 25

    # Parsing limits and defaults
    CHAT_TIMEZONE: str = "Asia/Karachi"
    MAX_CHAT_MESSAGES: int = 50000
    MAX_ZIP_UNCOMPRESSED_MB: int = 20
    MAX_ZIP_ENTRIES: int = 200

    # AI service
    AI_SERVICE_URL: str = "http://localhost:8001"
    AI_SERVICE_API_KEY: str | None = None
    AI_SERVICE_TIMEOUT_SECONDS: float = 60.0
    MAX_ANALYSIS_CHARS: int = 20000

    ADMIN_EMAIL: str | None = None
    ADMIN_PASSWORD: str | None = None
    ADMIN_FULL_NAME: str = "System Admin"
    ADMIN_SETUP_KEY: SecretStr | None = None

    CORS_ORIGINS: list[str] = ["http://localhost:5173"]
    AUTH_BROWSER_ORIGINS: list[str] = []

    @field_validator("ADMIN_SETUP_KEY")
    @classmethod
    def validate_admin_setup_key(cls, key: SecretStr | None) -> SecretStr | None:
        if key is not None and not re.fullmatch(r"[A-Za-z0-9_-]{43}", key.get_secret_value()):
            raise ValueError("Generate the administrator setup key with secrets.token_urlsafe(32)")
        return key

    @field_validator("CORS_ORIGINS", "AUTH_BROWSER_ORIGINS")
    @classmethod
    def validate_origins(cls, origins: list[str]) -> list[str]:
        for origin in origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username is not None
                or origin != f"{parsed.scheme}://{parsed.netloc}"
                or "*" in parsed.netloc
            ):
                raise ValueError("Use exact HTTP or HTTPS origins without paths or wildcards")
        return origins

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)


settings = Settings()
