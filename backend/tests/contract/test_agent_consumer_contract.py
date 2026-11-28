"""Contract tests written from the external assistant's point of view.

Every request goes through the public HTTP API via ``ExternalAssistant``. The
only internal access is backdating a draft expiry, because waiting 15 minutes
would make the suite impractical.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient

from app.models import ExpenseDraft
from tests.contract.consumer import ExternalAssistant
from tests.support import ApiUser
from tests.test_expenses import (
    add_member,
    create_expense,
    create_group,
    expense_payload,
)

ALICE_TELEGRAM = 920_001
BOB_TELEGRAM = 920_002


def draft_body(
    group_id: str,
    *,
    owner: ApiUser,
    participants: list[ApiUser],
    amount_minor: int = 10_001,
    currency: str = "EUR",
) -> dict[str, Any]:
    return {
        "group_id": group_id,
        "expense": expense_payload(
            owner=owner,
            participants=participants,
            amount_minor=amount_minor,
            currency=currency,
        ),
        "receipt_extraction": {
            "merchant": "Casa Pepe",
            "total_minor": amount_minor,
            "confidence": 0.93,
        },
        "source": {"type": "telegram", "message_id": "tg_msg_contract"},
    }


def test_assistant_happy_path(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)

    assistant = ExternalAssistant(
        client,
        user_headers=alice.headers,
        telegram_id=ALICE_TELEGRAM,
    )
    assistant.link_account()

    context_status, context_response = assistant.context()
    assert context_status == 200
    assert context_response["meta"]["request_id"]
    context = context_response["data"]
    assert context["telegram_linked_user"]["id"] == str(alice.id)
    assert [group["id"] for group in context["groups"]] == [group_id]
    assert {member["name"] for member in context["groups"][0]["members"]} == {
        "Alex",
        "Bob",
    }

    draft_status, draft_response = assistant.create_draft(
        draft_body(group_id, owner=alice, participants=[alice, bob])
    )
    assert draft_status == 201
    assert draft_response["meta"]["request_id"]
    draft = draft_response["data"]
    assert draft["status"] == "pending"
    assert draft["expires_at"]
    assert draft["preview"]["validation"]["total_shares_minor"] == 10_001
    assert draft["source"]["type"] == "telegram"

    confirm_status, confirm_response = assistant.confirm(draft["id"])
    assert confirm_status == 200
    expense = confirm_response["data"]
    assert expense["created_by"] == str(alice.id)
    assert expense["amount_minor"] == 10_001
    assert sum(item["amount_minor"] for item in expense["allocations"]) == 10_001

    replay_status, replay_response = assistant.confirm(draft["id"])
    assert replay_status == 200
    assert replay_response["data"]["id"] == expense["id"]

    user_view = client.get(
        f"/api/v1/expenses/{expense['id']}",
        headers=bob.headers,
    )
    assert user_view.status_code == 200

    fetched_status, fetched_response = assistant.get_draft(draft["id"])
    assert fetched_status == 200
    assert fetched_response["data"]["status"] == "confirmed"
    assert fetched_response["data"]["confirmed_expense_id"] == expense["id"]


def test_assistant_cancel_and_expiry_lifecycle(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    assistant = ExternalAssistant(
        client,
        user_headers=alice.headers,
        telegram_id=ALICE_TELEGRAM,
    )
    assistant.link_account()

    status, cancelled_response = assistant.create_draft(
        draft_body(group_id, owner=alice, participants=[alice])
    )
    assert status == 201
    cancelled_id = cancelled_response["data"]["id"]

    cancel_status, cancel_response = assistant.cancel(cancelled_id)
    assert cancel_status == 200
    assert cancel_response["data"]["status"] == "cancelled"
    again_status, again_response = assistant.cancel(cancelled_id)
    assert again_status == 200
    assert again_response["data"]["status"] == "cancelled"
    confirm_status, confirm_response = assistant.confirm(cancelled_id)
    assert confirm_status == 409
    assert confirm_response["error"]["code"] == "DRAFT_CANCELLED"

    status, expired_response = assistant.create_draft(
        draft_body(group_id, owner=alice, participants=[alice])
    )
    assert status == 201
    expired_id = expired_response["data"]["id"]
    with session_factory() as session:
        stored = session.get(ExpenseDraft, UUID(expired_id))
        assert stored is not None
        stored.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        session.commit()

    expired_status, expired_confirm = assistant.confirm(expired_id)
    assert expired_status == 409
    assert expired_confirm["error"]["code"] == "DRAFT_EXPIRED"

    fetched_status, fetched = assistant.get_draft(expired_id)
    assert fetched_status == 200
    assert fetched["data"]["status"] == "expired"


def test_assistant_reports_duplicate_candidates(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    assistant = ExternalAssistant(
        client,
        user_headers=alice.headers,
        telegram_id=ALICE_TELEGRAM,
    )
    assistant.link_account()

    status, existing = create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice], amount_minor=10_001),
    )
    assert status == 201

    draft_status, draft_response = assistant.create_draft(
        draft_body(group_id, owner=alice, participants=[alice])
    )
    assert draft_status == 201
    duplicates = draft_response["data"]["duplicate_candidates"]
    assert [item["id"] for item in duplicates] == [existing["data"]["id"]]


def test_assistant_authentication_and_isolation_contract(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)

    alice_assistant = ExternalAssistant(
        client,
        user_headers=alice.headers,
        telegram_id=ALICE_TELEGRAM,
    )
    bob_assistant = ExternalAssistant(
        client,
        user_headers=bob.headers,
        telegram_id=BOB_TELEGRAM,
    )
    alice_assistant.link_account()
    bob_assistant.link_account()

    unlinked = ExternalAssistant(
        client,
        user_headers=None,
        telegram_id=929_999,
    )
    unlinked_status, unlinked_body = unlinked.context()
    assert unlinked_status == 403
    assert unlinked_body["error"]["code"] == "TELEGRAM_NOT_LINKED"

    missing_token = client.get(
        "/api/v1/agent/context",
        headers={"X-Telegram-User-Id": str(ALICE_TELEGRAM)},
    )
    wrong_token = client.get(
        "/api/v1/agent/context",
        headers={
            "Authorization": "Bearer wrong-token",
            "X-Telegram-User-Id": str(ALICE_TELEGRAM),
        },
    )
    assert missing_token.status_code == 401
    assert missing_token.json()["error"]["code"] == "INVALID_AGENT_TOKEN"
    assert wrong_token.status_code == 401

    missing_telegram_header = client.get(
        "/api/v1/agent/context",
        headers={"Authorization": "Bearer test-agent-service-token-0123456789"},
    )
    assert missing_telegram_header.status_code == 422

    bad_telegram_id = client.get(
        "/api/v1/agent/context",
        headers={
            "Authorization": "Bearer test-agent-service-token-0123456789",
            "X-Telegram-User-Id": "not-a-number",
        },
    )
    assert bad_telegram_id.status_code == 401
    assert bad_telegram_id.json()["error"]["code"] == "INVALID_TELEGRAM_ID"

    status, draft_response = alice_assistant.create_draft(
        draft_body(group_id, owner=alice, participants=[alice, bob])
    )
    assert status == 201
    draft_id = draft_response["data"]["id"]

    bob_fetch_status, bob_fetch = bob_assistant.get_draft(draft_id)
    bob_confirm_status, bob_confirm = bob_assistant.confirm(draft_id)
    assert bob_fetch_status == 404
    assert bob_fetch["error"]["code"] == "DRAFT_NOT_FOUND"
    assert bob_confirm_status == 404
    assert bob_confirm["error"]["code"] == "DRAFT_NOT_FOUND"

    start_without_user = client.post("/api/v1/integrations/telegram/link/start")
    assert start_without_user.status_code == 401


def test_assistant_validation_contract(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    assistant = ExternalAssistant(
        client,
        user_headers=alice.headers,
        telegram_id=ALICE_TELEGRAM,
    )
    assistant.link_account()

    mismatch_status, mismatch = assistant.create_draft(
        draft_body(
            group_id,
            owner=alice,
            participants=[alice],
            currency="USD",
        )
    )
    assert mismatch_status == 422
    assert mismatch["error"]["code"] == "VALIDATION_ERROR"
    assert mismatch["error"]["request_id"]

    bob_group = create_group(client, bob)
    foreign_status, foreign = assistant.create_draft(
        draft_body(bob_group, owner=alice, participants=[alice])
    )
    assert foreign_status == 404
    assert foreign["error"]["code"] == "GROUP_NOT_FOUND"

    client.post(f"/api/v1/groups/{group_id}/archive", headers=alice.headers)
    archived_status, archived = assistant.create_draft(
        draft_body(group_id, owner=alice, participants=[alice])
    )
    assert archived_status == 409
    assert archived["error"]["code"] == "GROUP_ARCHIVED"
