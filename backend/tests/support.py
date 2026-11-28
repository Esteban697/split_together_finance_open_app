from datetime import UTC, datetime, timedelta
from typing import Any, NamedTuple
from uuid import UUID

import jwt
from fastapi.testclient import TestClient

TEST_ISSUER = "splittogether-test"
TEST_AUDIENCE = "splittogether-test"
TEST_SECRET = "test-secret-for-splittogether-api-tests-0123456789"
TEST_AGENT_TOKEN = "test-agent-service-token-0123456789"


class ApiUser(NamedTuple):
    id: UUID
    headers: dict[str, str]


def mint_token(
    subject: str | None,
    *,
    email: str = "alex@example.com",
    name: str = "Alex",
    expires_in: timedelta = timedelta(hours=1),
    issuer: str = TEST_ISSUER,
    audience: str = TEST_AUDIENCE,
) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "iss": issuer,
        "aud": audience,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_in).timestamp()),
        "email": email,
        "user_metadata": {"full_name": name},
    }
    if subject is not None:
        payload["sub"] = subject
    return jwt.encode(payload, TEST_SECRET, algorithm="HS256")


def agent_headers(telegram_id: int) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {TEST_AGENT_TOKEN}",
        "X-Telegram-User-Id": str(telegram_id),
    }


def link_telegram(
    client: TestClient,
    user_headers: dict[str, str],
    telegram_id: int,
) -> None:
    start = client.post(
        "/api/v1/integrations/telegram/link/start",
        headers=user_headers,
    )
    assert start.status_code == 201, start.text
    token = start.json()["data"]["token"]

    complete = client.post(
        "/api/v1/integrations/telegram/link/complete",
        json={"token": token},
        headers=agent_headers(telegram_id),
    )
    assert complete.status_code == 200, complete.text
