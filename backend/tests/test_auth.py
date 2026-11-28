from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.auth.firebase import FirebaseTokenVerifier
from app.core.errors import UnauthorizedError
from app.services.users import upsert_firebase_user


def test_missing_token_is_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/me")

    assert response.status_code == 401
    error = response.json()["error"]
    assert error["code"] == "UNAUTHENTICATED"
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_garbage_token_is_rejected(client: TestClient) -> None:
    response = client.get(
        "/api/v1/me",
        headers={"Authorization": "Bearer not-a-jwt"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_TOKEN"


def test_expired_token_is_rejected(
    client: TestClient,
    mint: Any,
) -> None:
    token = mint(str(uuid4()), expires_in=timedelta(minutes=-5))

    response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_TOKEN"


def test_wrong_issuer_is_rejected(client: TestClient, mint: Any) -> None:
    token = mint(str(uuid4()), issuer="https://attacker.example")

    response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_wrong_audience_is_rejected(client: TestClient, mint: Any) -> None:
    token = mint(str(uuid4()), audience="some-other-app")

    response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_subject_must_be_uuid(client: TestClient, mint: Any) -> None:
    token = mint("legacy-user-123")

    response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_TOKEN"


def test_missing_subject_is_rejected(client: TestClient, mint: Any) -> None:
    token = mint(None)

    response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_profile_is_provisioned_on_first_request(
    client: TestClient,
    make_user: Any,
) -> None:
    user = make_user("Alex", email="alex@example.com")

    response = client.get("/api/v1/me", headers=user.headers)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["id"] == str(user.id)
    assert data["display_name"] == "Alex"
    assert data["email"] == "alex@example.com"
    assert data["default_currency"] == "EUR"


def test_request_id_is_returned_for_success(
    client: TestClient,
    make_user: Any,
) -> None:
    user = make_user()

    response = client.get("/api/v1/me", headers=user.headers)

    request_id = response.headers["X-Request-ID"]
    assert request_id
    assert response.json()["meta"]["request_id"] == request_id


def _firebase_claims(**overrides: Any) -> dict[str, Any]:
    claims: dict[str, Any] = {
        "iss": "https://securetoken.google.com/demo-project",
        "aud": "demo-project",
        "sub": "firebase-uid-123",
        "email": "alex@example.com",
        "name": "Alex",
        "auth_time": 1_700_000_000,
        "iat": 1_700_000_000,
        "exp": 4_102_444_800,
    }
    claims.update(overrides)
    return claims


def test_firebase_verifier_maps_claims(monkeypatch: pytest.MonkeyPatch) -> None:
    claims = _firebase_claims()

    def fake_verify(
        token: str,
        request: Any,
        audience: str | None = None,
        clock_skew_in_seconds: int = 0,
    ) -> dict[str, Any]:
        assert token == "firebase-token"
        assert audience == "demo-project"
        assert clock_skew_in_seconds == 30
        return claims

    monkeypatch.setattr("app.auth.firebase.verify_firebase_token", fake_verify)
    verifier = FirebaseTokenVerifier("demo-project", leeway_seconds=30)

    principal = verifier.verify("firebase-token")

    assert principal.provider == "firebase"
    assert principal.subject == "firebase-uid-123"
    assert principal.email == "alex@example.com"
    assert principal.display_name == "Alex"


def test_firebase_verifier_rejects_wrong_issuer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    claims = _firebase_claims(iss="https://securetoken.google.com/other-project")

    def fake_verify(
        token: str,
        request: Any,
        audience: str | None = None,
        clock_skew_in_seconds: int = 0,
    ) -> dict[str, Any]:
        return claims

    monkeypatch.setattr("app.auth.firebase.verify_firebase_token", fake_verify)
    verifier = FirebaseTokenVerifier("demo-project")

    with pytest.raises(UnauthorizedError, match="issuer"):
        verifier.verify("firebase-token")


def test_firebase_verifier_rejects_invalid_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_verify(
        token: str,
        request: Any,
        audience: str | None = None,
        clock_skew_in_seconds: int = 0,
    ) -> dict[str, Any]:
        raise ValueError("bad token")

    monkeypatch.setattr("app.auth.firebase.verify_firebase_token", fake_verify)
    verifier = FirebaseTokenVerifier("demo-project")

    with pytest.raises(UnauthorizedError, match="Invalid or expired token"):
        verifier.verify("firebase-token")


def test_firebase_user_mapping_is_stable(
    session_factory: Any,
) -> None:
    with session_factory() as session:
        first = upsert_firebase_user(
            session,
            "firebase-uid-123",
            email="alex@example.com",
            display_name="Alex",
        )
        second = upsert_firebase_user(
            session,
            "firebase-uid-123",
            email="new-email@example.com",
            display_name="Different",
        )

    assert first.id == second.id
    assert second.firebase_uid == "firebase-uid-123"
    assert second.email == "new-email@example.com"
    assert second.display_name == "Alex"
