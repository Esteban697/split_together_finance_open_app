from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.models import Expense, ExpenseDraft
from tests.support import ApiUser, agent_headers, link_telegram
from tests.test_expenses import (
    add_member,
    create_expense,
    create_group,
    expense_payload,
)

ALICE_TELEGRAM = 910_001
BOB_TELEGRAM = 910_002


def context_headers(telegram_id: int = ALICE_TELEGRAM) -> dict[str, str]:
    return agent_headers(telegram_id)


def get_context(client: TestClient, telegram_id: int = ALICE_TELEGRAM) -> dict[str, Any]:
    response = client.get(
        "/api/v1/agent/context",
        headers=context_headers(telegram_id),
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def draft_body(
    group_id: str,
    *,
    owner: ApiUser,
    participants: list[ApiUser],
    amount_minor: int = 10_000,
    currency: str = "EUR",
    expense_date: str = "2026-11-28",
) -> dict[str, Any]:
    return {
        "group_id": group_id,
        "expense": expense_payload(
            owner=owner,
            participants=participants,
            amount_minor=amount_minor,
            currency=currency,
            expense_date=expense_date,
        ),
        "receipt_extraction": {
            "merchant": "Casa Pepe",
            "total_minor": amount_minor,
            "confidence": 0.93,
        },
        "source": {"type": "telegram", "message_id": "tg_msg_123"},
    }


def create_draft(
    client: TestClient,
    body: dict[str, Any],
    telegram_id: int = ALICE_TELEGRAM,
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/agent/expense-drafts",
        json=body,
        headers=context_headers(telegram_id),
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def test_agent_context_lists_groups_members_and_presets(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    client.post(
        f"/api/v1/groups/{group_id}/split-presets",
        json={
            "name": "60/40",
            "split": {
                "method": "percentage",
                "allocations": [
                    {"user_id": str(alice.id), "basis_points": 6000},
                    {"user_id": str(bob.id), "basis_points": 4000},
                ],
            },
        },
        headers=alice.headers,
    )
    archived_group = create_group(client, alice)
    client.post(
        f"/api/v1/groups/{archived_group}/archive",
        headers=alice.headers,
    )
    link_telegram(client, alice.headers, ALICE_TELEGRAM)

    context = get_context(client)

    assert context["telegram_linked_user"]["id"] == str(alice.id)
    assert context["telegram_linked_user"]["display_name"] == "Alex"
    assert [group["id"] for group in context["groups"]] == [group_id]

    group = context["groups"][0]
    assert group["currency"] == "EUR"
    assert {member["name"] for member in group["members"]} == {"Alex", "Bob"}
    assert group["presets"][0]["name"] == "60/40"
    assert group["presets"][0]["split"]["method"] == "percentage"
    basis_points = {
        item["user_id"]: item["basis_points"]
        for item in group["presets"][0]["split"]["allocations"]
    }
    assert basis_points == {str(alice.id): 6000, str(bob.id): 4000}


def test_agent_endpoints_require_service_token(client: TestClient) -> None:
    missing = client.get(
        "/api/v1/agent/context",
        headers={"X-Telegram-User-Id": str(ALICE_TELEGRAM)},
    )
    wrong = client.get(
        "/api/v1/agent/context",
        headers={
            "Authorization": "Bearer wrong-agent-token",
            "X-Telegram-User-Id": str(ALICE_TELEGRAM),
        },
    )

    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "INVALID_AGENT_TOKEN"
    assert wrong.status_code == 401


def test_unlinked_telegram_is_rejected(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    make_user("Alex")

    response = client.get(
        "/api/v1/agent/context",
        headers=context_headers(ALICE_TELEGRAM),
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "TELEGRAM_NOT_LINKED"


def test_removed_member_draft_hides_live_duplicates(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    link_telegram(client, bob.headers, BOB_TELEGRAM)
    create_expense(
        client,
        group_id,
        alice,
        expense_payload(
            owner=alice,
            participants=[alice],
            amount_minor=10_000,
            expense_date="2026-11-28",
        ),
    )

    draft = create_draft(
        client,
        draft_body(group_id, owner=bob, participants=[bob]),
        BOB_TELEGRAM,
    )
    assert draft["duplicate_candidates"]

    removed = client.delete(
        f"/api/v1/groups/{group_id}/members/{bob.id}",
        headers=alice.headers,
    )
    assert removed.status_code == 200, removed.text

    fetched = client.get(
        f"/api/v1/agent/expense-drafts/{draft['id']}",
        headers=context_headers(BOB_TELEGRAM),
    )

    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["data"]["duplicate_candidates"] == []


def test_draft_confirm_creates_exactly_one_expense(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    link_telegram(client, alice.headers, ALICE_TELEGRAM)

    draft = create_draft(
        client,
        draft_body(group_id, owner=alice, participants=[alice, bob]),
    )
    assert draft["status"] == "pending"
    assert draft["preview"]["validation"]["total_shares_minor"] == 10_000
    assert draft["duplicate_candidates"] == []
    assert draft["source"]["type"] == "telegram"

    confirm = client.post(
        f"/api/v1/agent/expense-drafts/{draft['id']}/confirm",
        headers=context_headers(),
    )
    replay = client.post(
        f"/api/v1/agent/expense-drafts/{draft['id']}/confirm",
        headers=context_headers(),
    )

    assert confirm.status_code == 200
    assert replay.status_code == 200
    expense = confirm.json()["data"]
    assert replay.json()["data"]["id"] == expense["id"]
    assert expense["created_by"] == str(alice.id)
    assert expense["amount_minor"] == 10_000
    assert sum(item["amount_minor"] for item in expense["allocations"]) == 10_000

    with session_factory() as session:
        count = session.scalar(select(func.count()).select_from(Expense))
        assert count == 1
        stored = session.get(ExpenseDraft, UUID(draft["id"]))
        assert stored is not None
        assert stored.status == "confirmed"
        assert stored.confirmed_expense_id is not None

    fetched = client.get(
        f"/api/v1/agent/expense-drafts/{draft['id']}",
        headers=context_headers(),
    )
    assert fetched.json()["data"]["status"] == "confirmed"


def test_cancel_draft(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    link_telegram(client, alice.headers, ALICE_TELEGRAM)
    draft = create_draft(
        client,
        draft_body(group_id, owner=alice, participants=[alice]),
    )

    cancel = client.post(
        f"/api/v1/agent/expense-drafts/{draft['id']}/cancel",
        headers=context_headers(),
    )
    again = client.post(
        f"/api/v1/agent/expense-drafts/{draft['id']}/cancel",
        headers=context_headers(),
    )
    confirm = client.post(
        f"/api/v1/agent/expense-drafts/{draft['id']}/confirm",
        headers=context_headers(),
    )

    assert cancel.status_code == 200
    assert cancel.json()["data"]["status"] == "cancelled"
    assert again.status_code == 200
    assert confirm.status_code == 409
    assert confirm.json()["error"]["code"] == "DRAFT_CANCELLED"


def test_expired_draft_cannot_be_confirmed(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    link_telegram(client, alice.headers, ALICE_TELEGRAM)
    draft = create_draft(
        client,
        draft_body(group_id, owner=alice, participants=[alice]),
    )

    with session_factory() as session:
        stored = session.get(ExpenseDraft, UUID(draft["id"]))
        assert stored is not None
        stored.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        session.commit()

    confirm = client.post(
        f"/api/v1/agent/expense-drafts/{draft['id']}/confirm",
        headers=context_headers(),
    )
    fetched = client.get(
        f"/api/v1/agent/expense-drafts/{draft['id']}",
        headers=context_headers(),
    )

    assert confirm.status_code == 409
    assert confirm.json()["error"]["code"] == "DRAFT_EXPIRED"
    assert fetched.json()["data"]["status"] == "expired"


def test_duplicate_candidates_are_reported(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    link_telegram(client, alice.headers, ALICE_TELEGRAM)
    status, body = create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice], amount_minor=10_000),
    )
    assert status == 201
    existing_id = body["data"]["id"]

    draft = create_draft(
        client,
        draft_body(group_id, owner=alice, participants=[alice]),
    )

    assert [item["id"] for item in draft["duplicate_candidates"]] == [existing_id]


def test_draft_validation_and_scope(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    link_telegram(client, alice.headers, ALICE_TELEGRAM)

    currency_mismatch = client.post(
        "/api/v1/agent/expense-drafts",
        json=draft_body(
            group_id,
            owner=alice,
            participants=[alice],
            currency="USD",
        ),
        headers=context_headers(),
    )
    assert currency_mismatch.status_code == 422

    bob_group = create_group(client, bob)
    foreign_group = client.post(
        "/api/v1/agent/expense-drafts",
        json=draft_body(bob_group, owner=alice, participants=[alice]),
        headers=context_headers(),
    )
    assert foreign_group.status_code == 404
    assert foreign_group.json()["error"]["code"] == "GROUP_NOT_FOUND"

    client.post(f"/api/v1/groups/{group_id}/archive", headers=alice.headers)
    archived = client.post(
        "/api/v1/agent/expense-drafts",
        json=draft_body(group_id, owner=alice, participants=[alice]),
        headers=context_headers(),
    )
    assert archived.status_code == 409
    assert archived.json()["error"]["code"] == "GROUP_ARCHIVED"


def test_confirm_fails_if_group_was_archived(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    link_telegram(client, alice.headers, ALICE_TELEGRAM)
    draft = create_draft(
        client,
        draft_body(group_id, owner=alice, participants=[alice]),
    )

    client.post(f"/api/v1/groups/{group_id}/archive", headers=alice.headers)
    confirm = client.post(
        f"/api/v1/agent/expense-drafts/{draft['id']}/confirm",
        headers=context_headers(),
    )

    assert confirm.status_code == 409
    assert confirm.json()["error"]["code"] == "GROUP_ARCHIVED"
    with session_factory() as session:
        count = session.scalar(select(func.count()).select_from(Expense))
        assert count == 0


def test_drafts_are_scoped_to_the_linked_user(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    link_telegram(client, alice.headers, ALICE_TELEGRAM)
    link_telegram(client, bob.headers, BOB_TELEGRAM)
    draft = create_draft(
        client,
        draft_body(group_id, owner=alice, participants=[alice, bob]),
    )

    fetched = client.get(
        f"/api/v1/agent/expense-drafts/{draft['id']}",
        headers=context_headers(BOB_TELEGRAM),
    )
    confirmed = client.post(
        f"/api/v1/agent/expense-drafts/{draft['id']}/confirm",
        headers=context_headers(BOB_TELEGRAM),
    )

    assert fetched.status_code == 404
    assert fetched.json()["error"]["code"] == "DRAFT_NOT_FOUND"
    assert confirmed.status_code == 404
