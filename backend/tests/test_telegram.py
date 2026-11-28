import hashlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models import TelegramLinkToken
from tests.support import ApiUser, agent_headers, link_telegram

AGENT_ID = 900_001


def telegram_headers(telegram_id: int = AGENT_ID) -> dict[str, str]:
    return agent_headers(telegram_id)


def test_link_start_complete_and_status(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")

    before = client.get(
        "/api/v1/integrations/telegram/link/status",
        headers=alice.headers,
    )
    assert before.status_code == 200
    assert before.json()["data"]["linked"] is False

    start = client.post(
        "/api/v1/integrations/telegram/link/start",
        headers=alice.headers,
    )
    assert start.status_code == 201
    start_data = start.json()["data"]
    assert start_data["token"]

    complete = client.post(
        "/api/v1/integrations/telegram/link/complete",
        json={"token": start_data["token"]},
        headers=telegram_headers(),
    )
    assert complete.status_code == 200
    complete_data = complete.json()["data"]
    assert complete_data["user_id"] == str(alice.id)
    assert complete_data["telegram_id"] == AGENT_ID

    after = client.get(
        "/api/v1/integrations/telegram/link/status",
        headers=alice.headers,
    )
    status = after.json()["data"]
    assert status["linked"] is True
    assert status["telegram_id"] == AGENT_ID
    assert status["linked_at"] is not None


def test_link_token_is_hashed_at_rest(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    start = client.post(
        "/api/v1/integrations/telegram/link/start",
        headers=alice.headers,
    )
    token = start.json()["data"]["token"]

    with session_factory() as session:
        stored = session.scalar(select(TelegramLinkToken))
        assert stored is not None
        assert stored.token_hash != token
        assert stored.token_hash == hashlib.sha256(token.encode("utf-8")).hexdigest()


def test_link_token_is_single_use(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    start = client.post(
        "/api/v1/integrations/telegram/link/start",
        headers=alice.headers,
    )
    token = start.json()["data"]["token"]

    first = client.post(
        "/api/v1/integrations/telegram/link/complete",
        json={"token": token},
        headers=telegram_headers(),
    )
    second = client.post(
        "/api/v1/integrations/telegram/link/complete",
        json={"token": token},
        headers=telegram_headers(AGENT_ID + 1),
    )

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "LINK_TOKEN_USED"


def test_expired_link_token_is_rejected(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    start = client.post(
        "/api/v1/integrations/telegram/link/start",
        headers=alice.headers,
    )
    token = start.json()["data"]["token"]

    with session_factory() as session:
        stored = session.scalar(select(TelegramLinkToken))
        assert stored is not None
        stored.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        session.commit()

    response = client.post(
        "/api/v1/integrations/telegram/link/complete",
        json={"token": token},
        headers=telegram_headers(),
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "LINK_TOKEN_EXPIRED"


def test_unknown_link_token_is_not_found(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    client.post(
        "/api/v1/integrations/telegram/link/start",
        headers=alice.headers,
    )

    response = client.post(
        "/api/v1/integrations/telegram/link/complete",
        json={"token": "definitely-not-a-token"},
        headers=telegram_headers(),
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "LINK_TOKEN_NOT_FOUND"


def test_link_complete_requires_agent_credentials(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    start = client.post(
        "/api/v1/integrations/telegram/link/start",
        headers=alice.headers,
    )
    token = start.json()["data"]["token"]

    missing = client.post(
        "/api/v1/integrations/telegram/link/complete",
        json={"token": token},
        headers={"X-Telegram-User-Id": str(AGENT_ID)},
    )
    wrong = client.post(
        "/api/v1/integrations/telegram/link/complete",
        json={"token": token},
        headers={
            "Authorization": "Bearer wrong-token",
            "X-Telegram-User-Id": str(AGENT_ID),
        },
    )
    no_header = client.post(
        "/api/v1/integrations/telegram/link/complete",
        json={"token": token},
        headers={"Authorization": "Bearer test-agent-service-token-0123456789"},
    )
    bad_id = client.post(
        "/api/v1/integrations/telegram/link/complete",
        json={"token": token},
        headers={
            "Authorization": "Bearer test-agent-service-token-0123456789",
            "X-Telegram-User-Id": "not-a-number",
        },
    )

    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "INVALID_AGENT_TOKEN"
    assert wrong.status_code == 401
    assert no_header.status_code == 422
    assert bad_id.status_code == 401
    assert bad_id.json()["error"]["code"] == "INVALID_TELEGRAM_ID"


def test_user_endpoints_require_user_authentication(client: TestClient) -> None:
    start = client.post("/api/v1/integrations/telegram/link/start")
    status = client.get("/api/v1/integrations/telegram/link/status")
    unlink = client.delete("/api/v1/integrations/telegram/link")

    for response in (start, status, unlink):
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_telegram_account_cannot_link_to_two_users(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    link_telegram(client, alice.headers, AGENT_ID)

    start_bob = client.post(
        "/api/v1/integrations/telegram/link/start",
        headers=bob.headers,
    )
    token = start_bob.json()["data"]["token"]
    complete = client.post(
        "/api/v1/integrations/telegram/link/complete",
        json={"token": token},
        headers=telegram_headers(AGENT_ID),
    )

    assert complete.status_code == 409
    assert complete.json()["error"]["code"] == "TELEGRAM_ALREADY_LINKED"


def test_start_rejects_already_linked_user(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    link_telegram(client, alice.headers, AGENT_ID)

    response = client.post(
        "/api/v1/integrations/telegram/link/start",
        headers=alice.headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "TELEGRAM_ALREADY_LINKED"


def test_unlink_is_idempotent_and_allows_relinking(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    link_telegram(client, alice.headers, AGENT_ID)

    first = client.delete(
        "/api/v1/integrations/telegram/link",
        headers=alice.headers,
    )
    second = client.delete(
        "/api/v1/integrations/telegram/link",
        headers=alice.headers,
    )

    assert first.status_code == 200
    assert first.json()["data"]["linked"] is False
    assert second.status_code == 200
    assert second.json()["data"]["linked"] is False

    link_telegram(client, alice.headers, AGENT_ID)
    status = client.get(
        "/api/v1/integrations/telegram/link/status",
        headers=alice.headers,
    )
    assert status.json()["data"]["linked"] is True
