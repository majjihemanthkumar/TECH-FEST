import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_ENV: str = "development"
    DEBUG: bool = True
    APP_TITLE: str = "Poly Techfest 2026-27"

    # Security
    SECRET_KEY: str = "dev-secret-key-polytechfest-2026-27-at-least-32-bytes-long"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    ADMIN_SESSION_EXPIRE_MINUTES: int = 120
    COOKIE_NAME: str = "polyfest_session"

    # Database
    DATABASE_URL: str = "sqlite:///./poly_techfest.db"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800

    # Production Host & Base URL (Ensures 127.0.0.1 is not hardcoded in QR codes)
    BASE_URL: str = "http://localhost:8000"

    # Security & Cookie Hardening
    SESSION_COOKIE_SECURE: bool = False  # Set True in production when HTTPS is active
    SESSION_COOKIE_SAMESITE: str = "lax"
    SESSION_COOKIE_HTTPONLY: bool = True
    MAX_LOGIN_ATTEMPTS: int = 5
    LOGIN_LOCKOUT_MINUTES: int = 15

    # Timezone
    TIMEZONE: str = "Asia/Kolkata"

    # Uploads
    UPLOAD_DIR: str = "./uploads"
    MAX_FILE_SIZE_MB: int = 10

    # Policy Toggles (DEC-01, DEC-07, Directive A5)
    GENERATE_ID_ON_SUBMIT: bool = False
    REQUIRE_PRINCIPAL_APPROVAL: bool = True
    ENFORCE_DIRECTIVE_A5: bool = False  # Directive A5: Principal review is strictly view-only; state-changing actions disabled regardless of REQUIRE_PRINCIPAL_APPROVAL
    NOTIFICATION_CHANNELS: str = "email"  # 'email', 'email,sms' per DEC-07
    NOTIFICATION_DEV_MODE: bool = True  # Fallback to dev console/file logging when True or SMTP unavailable
    ENABLE_SMS_MOCK: bool = True

    # SMTP Settings
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USER: Optional[str] = ""
    SMTP_PASSWORD: Optional[str] = ""
    SMTP_FROM: str = "notifications@polytechfest.dte.ap.gov.in"
    SMTP_USE_TLS: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def is_vercel(self) -> bool:
        return bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))

    @property
    def upload_root(self) -> str:
        # Vercel deployments mount the project directory read-only; /tmp is writable.
        if self.is_vercel and self.UPLOAD_DIR in ("./uploads", "uploads"):
            return "/tmp/uploads"
        return os.path.abspath(self.UPLOAD_DIR)

    def ensure_upload_dir(self, *parts: str) -> str:
        target = os.path.join(self.upload_root, *parts)
        os.makedirs(target, exist_ok=True)
        return target

    def resolve_stored_path(self, rel_path: str) -> str:
        normalized = rel_path.replace("\\", "/").lstrip("/")
        if normalized.startswith("uploads/"):
            normalized = normalized[len("uploads/"):]
        return os.path.join(self.upload_root, *normalized.split("/"))

    @property
    def is_sqlite(self) -> bool:
        return self.normalized_database_url.startswith("sqlite")

    @property
    def normalized_database_url(self) -> str:
        url = self.DATABASE_URL
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg2://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
        elif self.is_vercel and url == "sqlite:///./poly_techfest.db":
            url = "sqlite:////tmp/poly_techfest.db"
        return url


settings = Settings()
