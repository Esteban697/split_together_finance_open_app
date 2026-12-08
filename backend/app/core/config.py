from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Committed development-only secrets. Production startup refuses them.
DEV_JWT_SECRET = "dev-only-splittogether-jwt-secret-change-me-please"
DEV_AGENT_SERVICE_TOKEN = "dev-only-splittogether-agent-token-change-me"


class Settings(BaseSettings):
    """Application settings, loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SplitTogether API"
    app_version: str = "0.2.0"
    # Secure by default: an environment that forgets APP_ENV is treated as
    # production, so it cannot silently fall back to development auth or docs.
    app_env: str = "production"
    api_v1_prefix: str = "/api/v1"

    # Development default only; production values come from the environment.
    database_url: str = (
        "postgresql+psycopg://splittogether:splittogether_dev@localhost:5432/splittogether"
    )
    # Optional direct (unpooled) URL for Alembic; Neon's pooled endpoint is for app traffic.
    database_url_unpooled: str | None = None
    database_pool_size: int = Field(default=2, ge=1, le=10)
    database_pool_recycle_seconds: int = Field(default=300, ge=60, le=3600)
    database_connect_timeout_seconds: int = Field(default=10, ge=1, le=60)
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    # Authentication:
    # - dev: local HS256 tokens signed with AUTH_JWT_SECRET
    # - firebase: Firebase Authentication ID tokens for FIREBASE_PROJECT_ID
    auth_mode: Literal["dev", "firebase"] = "dev"
    auth_issuer: str = "splittogether-dev"
    auth_audience: str = "splittogether-local"
    auth_jwt_secret: SecretStr | None = None
    firebase_project_id: str | None = None
    auth_leeway_seconds: int = Field(default=30, ge=0, le=300)

    invitation_expiry_days: int = Field(default=7, ge=1, le=90)
    invitation_max_expiry_days: int = Field(default=30, ge=1, le=365)

    # Service-to-service credential for the external Telegram assistant.
    agent_service_token: SecretStr | None = None
    agent_draft_expiry_minutes: int = Field(default=15, ge=1, le=120)
    telegram_link_token_expiry_minutes: int = Field(default=10, ge=1, le=60)

    # Optional expense-intelligence model. Disabled by default; deterministic
    # suggestions remain available when this is off or the provider is unavailable.
    intelligence_llm_enabled: bool = False
    ollama_base_url: str = "https://ollama.com"
    ollama_model: str | None = None
    ollama_api_key: SecretStr | None = None
    ollama_timeout_seconds: float = Field(default=3.0, ge=0.5, le=15)
    # Per-user, per-feature daily ceiling for paid model calls. Deterministic
    # suggestions and recaps are not limited.
    ai_daily_call_limit: int = Field(default=100, ge=1, le=10_000)
    ai_minute_call_limit: int = Field(default=5, ge=1, le=1_000)
    # Per-user daily ceiling for storage-growing writes (groups, expenses,
    # drafts, invitations, presets and settlements).
    daily_write_limit: int = Field(default=200, ge=1, le=100_000)
    write_minute_limit: int = Field(default=20, ge=1, le=10_000)

    @model_validator(mode="after")
    def validate_settings(self) -> Self:
        if self.auth_mode == "dev":
            if self.auth_jwt_secret is None:
                raise ValueError("AUTH_JWT_SECRET is required when AUTH_MODE=dev.")
        elif not self.firebase_project_id:
            raise ValueError("FIREBASE_PROJECT_ID is required when AUTH_MODE=firebase.")

        if self.app_env == "production" and self.auth_mode != "firebase":
            raise ValueError("Production requires AUTH_MODE=firebase.")

        if any(origin.strip() == "*" for origin in self.cors_origins):
            raise ValueError(
                "CORS_ORIGINS must list explicit origins; the wildcard is not allowed."
            )

        if self.invitation_expiry_days > self.invitation_max_expiry_days:
            raise ValueError("INVITATION_EXPIRY_DAYS cannot exceed INVITATION_MAX_EXPIRY_DAYS.")

        if (
            self.app_env not in ("development", "test")
            and self.auth_jwt_secret is not None
            and self.auth_jwt_secret.get_secret_value() == DEV_JWT_SECRET
        ):
            raise ValueError("Refusing the development JWT secret outside development/test.")

        if (
            self.agent_service_token is not None
            and len(self.agent_service_token.get_secret_value()) < 16
        ):
            raise ValueError("AGENT_SERVICE_TOKEN must be at least 16 characters.")

        if (
            self.app_env not in ("development", "test")
            and self.agent_service_token is not None
            and self.agent_service_token.get_secret_value() == DEV_AGENT_SERVICE_TOKEN
        ):
            raise ValueError("Refusing the development agent token outside development/test.")

        if self.intelligence_llm_enabled and (not self.ollama_model or self.ollama_api_key is None):
            raise ValueError(
                "OLLAMA_MODEL and OLLAMA_API_KEY are required when INTELLIGENCE_LLM_ENABLED=true."
            )

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
