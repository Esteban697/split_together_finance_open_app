import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import DEV_AGENT_SERVICE_TOKEN, DEV_JWT_SECRET, Settings


def test_production_refuses_development_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="development JWT secret"):
        Settings(
            app_env="production",
            auth_jwt_secret=DEV_JWT_SECRET,
            auth_jwks_url=None,
            _env_file=None,
        )


def test_exactly_one_auth_source_is_required() -> None:
    with pytest.raises(ValidationError, match="exactly one"):
        Settings(
            app_env="test",
            auth_jwt_secret=None,
            auth_jwks_url=None,
            _env_file=None,
        )

    with pytest.raises(ValidationError, match="exactly one"):
        Settings(
            app_env="test",
            auth_jwt_secret=SecretStr("a-secret"),
            auth_jwks_url="https://example.invalid/jwks.json",
            _env_file=None,
        )


def test_invitation_expiry_cannot_exceed_maximum() -> None:
    with pytest.raises(ValidationError, match="INVITATION_EXPIRY_DAYS"):
        Settings(
            app_env="test",
            auth_jwt_secret=SecretStr("a-secret"),
            auth_jwks_url=None,
            invitation_expiry_days=60,
            invitation_max_expiry_days=30,
            _env_file=None,
        )


def test_agent_token_must_be_long_enough() -> None:
    with pytest.raises(ValidationError, match="at least 16"):
        Settings(
            app_env="test",
            auth_jwt_secret=SecretStr("a-secret"),
            auth_jwks_url=None,
            agent_service_token=SecretStr("short"),
            _env_file=None,
        )


def test_production_refuses_development_agent_token() -> None:
    with pytest.raises(ValidationError, match="development agent token"):
        Settings(
            app_env="production",
            auth_jwt_secret=SecretStr("a-secret"),
            auth_jwks_url=None,
            agent_service_token=SecretStr(DEV_AGENT_SERVICE_TOKEN),
            _env_file=None,
        )
