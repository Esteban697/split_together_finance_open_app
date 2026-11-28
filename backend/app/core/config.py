from functools import lru_cache
from typing import Self

from pydantic import Field, HttpUrl, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Committed development-only secret. Production startup refuses to use it.
DEV_JWT_SECRET = "dev-only-splittogether-jwt-secret-change-me-please"


class Settings(BaseSettings):
    """Application settings, loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SplitTogether API"
    app_version: str = "0.2.0"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"

    # Development default only; production values come from the environment.
    database_url: str = (
        "postgresql+psycopg://splittogether:splittogether_dev@localhost:5432/splittogether"
    )
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    # Authentication. Configure exactly one of:
    # - AUTH_JWT_SECRET: HS256 tokens (local development and legacy Supabase)
    # - AUTH_JWKS_URL: asymmetric Supabase signing keys (recommended in production)
    auth_issuer: str = "splittogether-dev"
    auth_audience: str = "splittogether-local"
    auth_jwt_secret: SecretStr | None = None
    auth_jwks_url: HttpUrl | None = None
    auth_leeway_seconds: int = Field(default=30, ge=0, le=300)

    invitation_expiry_days: int = Field(default=7, ge=1, le=90)
    invitation_max_expiry_days: int = Field(default=30, ge=1, le=365)

    @model_validator(mode="after")
    def validate_auth(self) -> Self:
        if (self.auth_jwt_secret is None) == (self.auth_jwks_url is None):
            raise ValueError(
                "Configure exactly one of AUTH_JWT_SECRET (HS256) "
                "or AUTH_JWKS_URL (asymmetric keys)."
            )
        if self.invitation_expiry_days > self.invitation_max_expiry_days:
            raise ValueError("INVITATION_EXPIRY_DAYS cannot exceed INVITATION_MAX_EXPIRY_DAYS.")
        if (
            self.app_env == "production"
            and self.auth_jwt_secret is not None
            and self.auth_jwt_secret.get_secret_value() == DEV_JWT_SECRET
        ):
            raise ValueError("Refusing to start in production with the development JWT secret.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
