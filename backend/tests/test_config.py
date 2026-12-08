import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import DEV_AGENT_SERVICE_TOKEN, DEV_JWT_SECRET, Settings


def test_dev_mode_requires_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="AUTH_JWT_SECRET"):
        Settings(
            app_env="test",
            auth_mode="dev",
            auth_jwt_secret=None,
            _env_file=None,
        )


def test_firebase_mode_requires_project_id() -> None:
    with pytest.raises(ValidationError, match="FIREBASE_PROJECT_ID"):
        Settings(
            app_env="test",
            auth_mode="firebase",
            firebase_project_id=None,
            auth_jwt_secret=SecretStr("a-secret"),
            _env_file=None,
        )


def test_production_requires_firebase_mode() -> None:
    with pytest.raises(ValidationError, match="Production requires AUTH_MODE=firebase"):
        Settings(
            app_env="production",
            auth_mode="dev",
            auth_jwt_secret=SecretStr("a-secret"),
            _env_file=None,
        )


def test_production_refuses_development_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="development JWT secret"):
        Settings(
            app_env="production",
            auth_mode="firebase",
            firebase_project_id="demo-project",
            auth_jwt_secret=SecretStr(DEV_JWT_SECRET),
            _env_file=None,
        )


def test_valid_firebase_production_settings() -> None:
    settings = Settings(
        app_env="production",
        auth_mode="firebase",
        firebase_project_id="demo-project",
        auth_jwt_secret=None,
        _env_file=None,
    )

    assert settings.auth_mode == "firebase"
    assert settings.firebase_project_id == "demo-project"


def test_cors_wildcard_is_rejected() -> None:
    with pytest.raises(ValidationError, match="wildcard"):
        Settings(
            app_env="test",
            auth_mode="dev",
            auth_jwt_secret=SecretStr("a-secret"),
            cors_origins=["*"],
            _env_file=None,
        )


def test_invitation_expiry_cannot_exceed_maximum() -> None:
    with pytest.raises(ValidationError, match="INVITATION_EXPIRY_DAYS"):
        Settings(
            app_env="test",
            auth_mode="dev",
            auth_jwt_secret=SecretStr("a-secret"),
            invitation_expiry_days=60,
            invitation_max_expiry_days=30,
            _env_file=None,
        )


def test_agent_token_must_be_long_enough() -> None:
    with pytest.raises(ValidationError, match="at least 16"):
        Settings(
            app_env="test",
            auth_mode="dev",
            auth_jwt_secret=SecretStr("a-secret"),
            agent_service_token=SecretStr("short"),
            _env_file=None,
        )


def test_production_refuses_development_agent_token() -> None:
    with pytest.raises(ValidationError, match="development agent token"):
        Settings(
            app_env="production",
            auth_mode="firebase",
            firebase_project_id="demo-project",
            auth_jwt_secret=None,
            agent_service_token=SecretStr(DEV_AGENT_SERVICE_TOKEN),
            _env_file=None,
        )


def test_llm_mode_requires_model_and_key() -> None:
    with pytest.raises(ValidationError, match="OLLAMA_MODEL"):
        Settings(
            app_env="test",
            auth_mode="dev",
            auth_jwt_secret=SecretStr("a-secret"),
            intelligence_llm_enabled=True,
            _env_file=None,
        )


def test_llm_mode_accepts_model_and_key() -> None:
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("a-secret"),
        intelligence_llm_enabled=True,
        ollama_model="test-model",
        ollama_api_key=SecretStr("test-key"),
        _env_file=None,
    )

    assert settings.intelligence_llm_enabled is True
    assert settings.ollama_model == "test-model"
