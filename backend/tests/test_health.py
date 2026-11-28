from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app, create_app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_api_root() -> None:
    response = client.get("/api/v1")

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "SplitTogether API"
    assert body["api"] == "v1"


def test_unknown_route_uses_error_envelope() -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "NOT_FOUND"
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_docs_are_available_outside_production() -> None:
    assert app.docs_url == "/docs"
    assert app.openapi_url == "/openapi.json"


def test_docs_are_disabled_in_production(monkeypatch) -> None:
    production = Settings(
        app_env="production",
        auth_mode="firebase",
        firebase_project_id="demo-project",
        auth_jwt_secret=None,
        _env_file=None,
    )
    monkeypatch.setattr("app.main.get_settings", lambda: production)

    production_app = create_app()

    assert production_app.docs_url is None
    assert production_app.redoc_url is None
    assert production_app.openapi_url is None
    with TestClient(production_app) as production_client:
        assert production_client.get("/docs").status_code == 404
        assert production_client.get("/openapi.json").status_code == 404
