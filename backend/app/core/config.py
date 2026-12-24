from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import unquote

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-backed settings for the lightweight local application."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="Company AI", min_length=1, max_length=100)
    app_version: str = Field(default="0.1.0", pattern=r"^\d+\.\d+\.\d+$")
    app_env: Literal["development", "test", "production"] = "development"
    debug: bool = False

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    api_prefix: str = "/api/v1"

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    storage_root: Path = Path("local_storage")
    database_url: str = "sqlite:///./local_storage/database/company_ai.db"
    database_busy_timeout_ms: int = Field(default=5000, ge=100, le=60000)
    database_wal_enabled: bool = True

    auth_enabled: bool = False
    auth_jwt_secret: str | None = None
    auth_jwt_algorithm: Literal["HS256"] = "HS256"
    auth_jwt_issuer: str = "company-ai"
    auth_jwt_audience: str = "company-ai-api"
    auth_access_token_expire_minutes: int = Field(default=15, ge=5, le=60)
    auth_refresh_token_expire_days: int = Field(default=7, ge=1, le=30)
    auth_session_absolute_days: int = Field(default=7, ge=1, le=30)
    auth_max_login_attempts: int = Field(default=5, ge=2, le=20)
    auth_login_lockout_minutes: int = Field(default=15, ge=1, le=60)
    auth_cookie_secure: bool = False
    auth_cookie_samesite: Literal["lax", "strict"] = "lax"
    auth_cookie_name: str = "company_ai_refresh"
    auth_csrf_cookie_name: str = "company_ai_csrf"

    @field_validator("api_host")
    @classmethod
    def validate_loopback_host(cls, value: str) -> str:
        if value not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("API_HOST must be a loopback address for the local POC.")
        return value

    @field_validator("api_prefix")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        if not value.startswith("/") or value.endswith("/"):
            raise ValueError("API_PREFIX must start with '/' and must not end with '/'.")
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, values: list[str]) -> list[str]:
        if not values:
            raise ValueError("At least one CORS origin is required.")
        if "*" in values:
            raise ValueError("Wildcard CORS origins are not permitted.")
        for origin in values:
            if not origin.startswith(("http://localhost:", "http://127.0.0.1:")):
                raise ValueError("CORS origins must be local frontend origins.")
        return values

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if value == "sqlite:///:memory:":
            return value
        if not value.startswith("sqlite:///"):
            raise ValueError("DATABASE_URL must use a local SQLite URL.")
        database_path = unquote(value.removeprefix("sqlite:///"))
        if not database_path or database_path in {".", "/"}:
            raise ValueError("DATABASE_URL must identify a database file.")
        return value

    @model_validator(mode="after")
    def validate_authentication_settings(self) -> Settings:
        if self.auth_enabled:
            if self.auth_jwt_secret is None or len(self.auth_jwt_secret.encode("utf-8")) < 32:
                raise ValueError(
                    "AUTH_JWT_SECRET must contain at least 256 bits when authentication is enabled."
                )
            if self.app_env == "production" and not self.auth_cookie_secure:
                raise ValueError("AUTH_COOKIE_SECURE must be enabled in production.")
        return self

    @property
    def project_root(self) -> Path:
        return Path(__file__).resolve().parents[3]

    @property
    def resolved_storage_root(self) -> Path:
        root = self.storage_root
        return (root if root.is_absolute() else self.project_root / root).resolve()

    @property
    def database_path(self) -> Path | None:
        if self.database_url == "sqlite:///:memory:":
            return None
        raw_path = Path(unquote(self.database_url.removeprefix("sqlite:///")))
        database_path = (
            raw_path if raw_path.is_absolute() else self.project_root / raw_path
        ).resolve()
        try:
            database_path.relative_to(self.resolved_storage_root)
        except ValueError as error:
            raise ValueError("DATABASE_URL must point inside STORAGE_ROOT.") from error
        return database_path

    @property
    def resolved_database_url(self) -> str:
        database_path = self.database_path
        if database_path is None:
            return self.database_url
        return f"sqlite:///{database_path.as_posix()}"

    def ensure_storage_directories(self) -> None:
        self.resolved_storage_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        for directory in ("database", "documents", "datasets", "backups"):
            (self.resolved_storage_root / directory).mkdir(mode=0o700, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
