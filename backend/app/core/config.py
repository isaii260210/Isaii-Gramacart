"""Application settings loaded from environment variables and backend/.env."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized configuration for the GramaKart FastAPI service."""

    app_name: str = "GramaKart API"
    app_version: str = "0.1.0"
    app_env: str = "development"
    app_debug: bool = True
    api_v1_prefix: str = "/api/v1"

    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    # Supabase & PostgreSQL (server-side only; never exposed to frontend)
    supabase_url: str | None = None
    supabase_secret_key: str | None = None
    supabase_jwt_audience: str = "authenticated"
    supabase_jwt_secret: str | None = None
    supabase_jwks_timeout_seconds: float = 5.0
    database_url: str | None = None

    # MVP Business Defaults (used in Phase 2B+)
    settlement_hold_days: int = 7
    reservation_ttl_minutes: int = 15
    cod_enabled: bool = False
    simulated_payments_enabled: bool = True
    field_encryption_key: str | None = None

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """Support comma-separated CORS_ORIGINS strings in .env files."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator(
        "database_url",
        "supabase_url",
        "supabase_secret_key",
        "supabase_jwt_secret",
        "field_encryption_key",
        mode="before",
    )
    @classmethod
    def empty_string_to_none(cls, value: str | None) -> str | None:
        """Treat blank env vars from templates as unset (None)."""
        if isinstance(value, str) and not value.strip():
            return None
        return value


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so .env is parsed once per process."""
    return Settings()
