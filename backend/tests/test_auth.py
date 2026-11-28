from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.auth.jwt import TokenVerifier
from app.core.config import Settings
from app.core.errors import UnauthorizedError
from tests.support import TEST_AUDIENCE, TEST_ISSUER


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


def test_jwks_verifier_accepts_rs256_token() -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    settings = Settings(
        app_env="test",
        auth_issuer=TEST_ISSUER,
        auth_audience=TEST_AUDIENCE,
        auth_jwt_secret=None,
        auth_jwks_url="https://example.invalid/jwks.json",
    )
    verifier = TokenVerifier(settings)

    class StubJwksClient:
        def get_signing_key_from_jwt(self, token: str) -> SimpleNamespace:
            return SimpleNamespace(key=public_key)

    verifier._jwks_client = StubJwksClient()  # type: ignore[assignment]

    subject = str(uuid4())
    token = jwt.encode(
        {
            "sub": subject,
            "iss": TEST_ISSUER,
            "aud": TEST_AUDIENCE,
            "exp": 4_102_444_800,
        },
        private_key,
        algorithm="RS256",
    )

    principal = verifier.verify(token)

    assert principal.subject == subject


def test_jwks_verifier_rejects_bad_signature() -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    settings = Settings(
        app_env="test",
        auth_issuer=TEST_ISSUER,
        auth_audience=TEST_AUDIENCE,
        auth_jwt_secret=None,
        auth_jwks_url="https://example.invalid/jwks.json",
    )
    verifier = TokenVerifier(settings)

    class StubJwksClient:
        def get_signing_key_from_jwt(self, token: str) -> SimpleNamespace:
            return SimpleNamespace(key=public_key)

    verifier._jwks_client = StubJwksClient()  # type: ignore[assignment]

    token = jwt.encode(
        {
            "sub": str(uuid4()),
            "iss": TEST_ISSUER,
            "aud": TEST_AUDIENCE,
            "exp": 4_102_444_800,
        },
        other_key,
        algorithm="RS256",
    )

    with pytest.raises(UnauthorizedError, match="Invalid or expired token"):
        verifier.verify(token)
