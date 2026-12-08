from collections.abc import Callable
from datetime import date
from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.models import Expense
from tests.support import ApiUser


def create_group(client: TestClient, owner: ApiUser) -> str:
    response = client.post(
        "/api/v1/groups",
        json={"name": "Portugal Trip", "currency": "EUR"},
        headers=owner.headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]["id"]


def add_member(
    client: TestClient,
    admin: ApiUser,
    member: ApiUser,
    group_id: str,
) -> None:
    invitation = client.post(
        f"/api/v1/groups/{group_id}/invitations",
        json={},
        headers=admin.headers,
    )
    assert invitation.status_code == 201, invitation.text
    accepted = client.post(
        "/api/v1/invitations/accept",
        json={"token": invitation.json()["data"]["token"]},
        headers=member.headers,
    )
    assert accepted.status_code == 200, accepted.text


def expense_payload(
    *,
    owner: ApiUser,
    participants: list[ApiUser],
    amount_minor: int = 10_001,
    currency: str = "EUR",
    category: str = "food_drink",
    description: str = "Dinner at Casa Pepe",
    expense_date: str = "2026-11-28",
    payer: ApiUser | None = None,
) -> dict[str, Any]:
    payer = payer or owner
    return {
        "description": description,
        "amount_minor": amount_minor,
        "currency": currency,
        "category": category,
        "expense_date": expense_date,
        "payer_allocations": [{"user_id": str(payer.id), "amount_minor": amount_minor}],
        "split": {
            "method": "equal",
            "participant_user_ids": [str(user.id) for user in participants],
        },
    }


def create_expense(
    client: TestClient,
    group_id: str,
    user: ApiUser,
    payload: dict[str, Any],
    *,
    idempotency_key: str | None = None,
) -> tuple[int, dict[str, Any]]:
    headers = dict(user.headers)
    if idempotency_key is not None:
        headers["Idempotency-Key"] = idempotency_key
    response = client.post(
        f"/api/v1/groups/{group_id}/expenses",
        json=payload,
        headers=headers,
    )
    return response.status_code, response.json()


def test_preview_equal_split(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)

    response = client.post(
        f"/api/v1/groups/{group_id}/expenses/preview",
        json=expense_payload(owner=alice, participants=[alice, bob]),
        headers=alice.headers,
    )

    assert response.status_code == 200
    preview = response.json()["data"]
    assert preview["valid"] is True
    assert preview["expense"]["currency"] == "EUR"
    assert preview["validation"] == {
        "total_shares_minor": 10_001,
        "remaining_minor": 0,
    }
    assert {item["user_id"] for item in preview["allocations"]} == {
        str(alice.id),
        str(bob.id),
    }
    assert sum(item["amount_minor"] for item in preview["allocations"]) == 10_001


def test_preview_exact_split_mismatch_fails(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    payload = {
        "description": "Lunch",
        "amount_minor": 10_001,
        "payer_allocations": [{"user_id": str(alice.id), "amount_minor": 10_001}],
        "split": {
            "method": "exact",
            "allocations": [{"user_id": str(alice.id), "amount_minor": 9_000}],
        },
    }

    response = client.post(
        f"/api/v1/groups/{group_id}/expenses/preview",
        json=payload,
        headers=alice.headers,
    )

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert any(detail["reason"] == "sum_mismatch" for detail in error["details"])


def test_create_and_read_expense(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)

    status, body = create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob]),
    )

    assert status == 201
    expense = body["data"]
    assert expense["amount_minor"] == 10_001
    assert expense["split_method"] == "equal"
    assert sum(item["amount_minor"] for item in expense["allocations"]) == 10_001
    assert expense["payer_allocations"][0]["amount_minor"] == 10_001

    detail = client.get(f"/api/v1/expenses/{expense['id']}", headers=bob.headers)
    assert detail.status_code == 200
    assert detail.json()["data"]["description"] == "Dinner at Casa Pepe"

    listing = client.get(f"/api/v1/groups/{group_id}/expenses", headers=bob.headers)
    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()["data"]["items"]] == [expense["id"]]


def test_expense_defaults_date_to_today(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    payload = expense_payload(owner=alice, participants=[alice])
    payload.pop("expense_date")

    status, body = create_expense(client, group_id, alice, payload)

    assert status == 201
    assert body["data"]["expense_date"] == date.today().isoformat()


def test_non_member_cannot_touch_expenses(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    carol = make_user("Carol")
    group_id = create_group(client, alice)
    status, body = create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice]),
    )
    assert status == 201
    expense_id = body["data"]["id"]

    preview = client.post(
        f"/api/v1/groups/{group_id}/expenses/preview",
        json=expense_payload(owner=alice, participants=[alice]),
        headers=carol.headers,
    )
    create = client.post(
        f"/api/v1/groups/{group_id}/expenses",
        json=expense_payload(owner=alice, participants=[alice]),
        headers=carol.headers,
    )
    listing = client.get(f"/api/v1/groups/{group_id}/expenses", headers=carol.headers)
    detail = client.get(f"/api/v1/expenses/{expense_id}", headers=carol.headers)

    for response in (preview, create, listing):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "GROUP_NOT_FOUND"
    assert detail.status_code == 404
    assert detail.json()["error"]["code"] == "EXPENSE_NOT_FOUND"


def test_expense_currency_must_match_group(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)

    response = client.post(
        f"/api/v1/groups/{group_id}/expenses/preview",
        json=expense_payload(
            owner=alice,
            participants=[alice],
            currency="USD",
        ),
        headers=alice.headers,
    )

    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert any(detail["reason"] == "currency_mismatch" for detail in details)


def test_participant_must_belong_to_group(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    carol = make_user("Carol")
    group_id = create_group(client, alice)

    response = client.post(
        f"/api/v1/groups/{group_id}/expenses/preview",
        json=expense_payload(owner=alice, participants=[alice, carol]),
        headers=alice.headers,
    )

    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert any(
        detail["reason"] == "not_a_member" and detail.get("user_id") == str(carol.id)
        for detail in details
    )


def test_payer_must_belong_to_group(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    carol = make_user("Carol")
    group_id = create_group(client, alice)

    response = client.post(
        f"/api/v1/groups/{group_id}/expenses/preview",
        json=expense_payload(owner=alice, participants=[alice], payer=carol),
        headers=alice.headers,
    )

    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert any(
        detail["reason"] == "not_a_member" and detail.get("user_id") == str(carol.id)
        for detail in details
    )


def test_idempotent_creation_returns_same_expense(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    payload = expense_payload(owner=alice, participants=[alice])
    key = str(uuid4())

    first_status, first = create_expense(client, group_id, alice, payload, idempotency_key=key)
    second_status, second = create_expense(client, group_id, alice, payload, idempotency_key=key)

    assert first_status == 201
    assert second_status == 200
    assert first["data"]["id"] == second["data"]["id"]

    with session_factory() as session:
        count = session.scalar(select(func.count()).select_from(Expense))
        assert count == 1


def test_replaying_idempotency_key_after_delete_is_rejected(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    payload = expense_payload(owner=alice, participants=[alice])
    key = str(uuid4())

    status, first = create_expense(client, group_id, alice, payload, idempotency_key=key)
    assert status == 201
    expense_id = first["data"]["id"]

    deleted = client.delete(f"/api/v1/expenses/{expense_id}", headers=alice.headers)
    assert deleted.status_code == 200, deleted.text

    replay_status, replay = create_expense(
        client,
        group_id,
        alice,
        payload,
        idempotency_key=key,
    )

    assert replay_status == 409
    assert replay["error"]["code"] == "IDEMPOTENCY_KEY_DELETED"


def test_invalid_idempotency_key_is_rejected(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)

    status, body = create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice]),
        idempotency_key="not-a-uuid",
    )

    assert status == 422
    assert body["error"]["code"] == "VALIDATION_ERROR"


def test_soft_delete_hides_expense_but_keeps_row(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    _, body = create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob]),
    )
    expense_id = body["data"]["id"]

    forbidden = client.delete(f"/api/v1/expenses/{expense_id}", headers=bob.headers)
    deleted = client.delete(f"/api/v1/expenses/{expense_id}", headers=alice.headers)

    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "EXPENSE_FORBIDDEN"
    assert deleted.status_code == 200
    assert deleted.json()["data"]["deleted_at"] is not None

    detail = client.get(f"/api/v1/expenses/{expense_id}", headers=alice.headers)
    listing = client.get(f"/api/v1/groups/{group_id}/expenses", headers=alice.headers)
    assert detail.status_code == 404
    assert detail.json()["error"]["code"] == "EXPENSE_NOT_FOUND"
    assert listing.json()["data"]["items"] == []

    with session_factory() as session:
        row = session.get(Expense, UUID(expense_id))
        assert row is not None
        assert row.deleted_at is not None


def test_admin_can_edit_any_expense_but_member_cannot(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    _, body = create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob]),
    )
    expense_id = body["data"]["id"]

    member_edit = client.patch(
        f"/api/v1/expenses/{expense_id}",
        json={"description": "Bob was here"},
        headers=bob.headers,
    )
    admin_edit = client.patch(
        f"/api/v1/expenses/{expense_id}",
        json={"description": "Dinner in Lisbon"},
        headers=alice.headers,
    )

    assert member_edit.status_code == 403
    assert member_edit.json()["error"]["code"] == "EXPENSE_FORBIDDEN"
    assert admin_edit.status_code == 200
    assert admin_edit.json()["data"]["description"] == "Dinner in Lisbon"


def test_amount_change_requires_new_allocations(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    _, body = create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob]),
    )
    expense_id = body["data"]["id"]

    amount_only = client.patch(
        f"/api/v1/expenses/{expense_id}",
        json={"amount_minor": 20_000},
        headers=alice.headers,
    )
    full_update = client.patch(
        f"/api/v1/expenses/{expense_id}",
        json={
            "amount_minor": 20_000,
            "payer_allocations": [{"user_id": str(alice.id), "amount_minor": 20_000}],
            "split": {
                "method": "equal",
                "participant_user_ids": [str(alice.id), str(bob.id)],
            },
        },
        headers=alice.headers,
    )

    assert amount_only.status_code == 422
    reasons = [detail["reason"] for detail in amount_only.json()["error"]["details"]]
    assert "required_when_amount_changes" in reasons

    assert full_update.status_code == 200
    updated = full_update.json()["data"]
    assert updated["amount_minor"] == 20_000
    assert sum(item["amount_minor"] for item in updated["allocations"]) == 20_000
    assert updated["payer_allocations"][0]["amount_minor"] == 20_000


def test_archived_group_rejects_expense_mutations(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    _, body = create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice]),
    )
    expense_id = body["data"]["id"]

    client.post(f"/api/v1/groups/{group_id}/archive", headers=alice.headers)

    create = client.post(
        f"/api/v1/groups/{group_id}/expenses",
        json=expense_payload(owner=alice, participants=[alice]),
        headers=alice.headers,
    )
    patch = client.patch(
        f"/api/v1/expenses/{expense_id}",
        json={"description": "Nope"},
        headers=alice.headers,
    )
    detail = client.get(f"/api/v1/expenses/{expense_id}", headers=alice.headers)

    assert create.status_code == 409
    assert create.json()["error"]["code"] == "GROUP_ARCHIVED"
    assert patch.status_code == 409
    assert detail.status_code == 200


def test_group_currency_locks_after_expenses(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice]),
    )

    response = client.patch(
        f"/api/v1/groups/{group_id}",
        json={"currency": "USD"},
        headers=alice.headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "GROUP_CURRENCY_LOCKED"


def test_expense_list_pagination_and_filters(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)

    created_ids = []
    specs = [
        ("Dinner", 10_000, "food_drink", "2026-11-01", [alice, bob], alice),
        ("Taxi", 20_000, "transportation", "2026-11-15", [alice], bob),
        ("Museum", 30_000, "entertainment", "2026-12-01", [alice, bob], alice),
    ]
    for description, amount, category, expense_date, participants, payer in specs:
        payload = expense_payload(
            owner=alice,
            participants=participants,
            payer=payer,
            amount_minor=amount,
            category=category,
            description=description,
            expense_date=expense_date,
        )
        status, body = create_expense(client, group_id, alice, payload)
        assert status == 201
        created_ids.append(body["data"]["id"])

    first_page = client.get(
        f"/api/v1/groups/{group_id}/expenses",
        params={"limit": 2},
        headers=alice.headers,
    )
    first_data = first_page.json()["data"]
    assert len(first_data["items"]) == 2
    assert first_data["next_cursor"] is not None

    second_page = client.get(
        f"/api/v1/groups/{group_id}/expenses",
        params={"limit": 2, "cursor": first_data["next_cursor"]},
        headers=alice.headers,
    )
    second_data = second_page.json()["data"]
    assert len(second_data["items"]) == 1
    assert second_data["next_cursor"] is None

    paged_ids = [item["id"] for item in first_data["items"]] + [
        item["id"] for item in second_data["items"]
    ]
    assert set(paged_ids) == set(created_ids)

    food = client.get(
        f"/api/v1/groups/{group_id}/expenses",
        params={"category": "food_drink"},
        headers=alice.headers,
    )
    assert [item["description"] for item in food.json()["data"]["items"]] == ["Dinner"]

    date_range = client.get(
        f"/api/v1/groups/{group_id}/expenses",
        params={"from_date": "2026-11-10", "to_date": "2026-11-30"},
        headers=alice.headers,
    )
    assert [item["description"] for item in date_range.json()["data"]["items"]] == ["Taxi"]

    search = client.get(
        f"/api/v1/groups/{group_id}/expenses",
        params={"q": "taxi"},
        headers=alice.headers,
    )
    assert [item["description"] for item in search.json()["data"]["items"]] == ["Taxi"]

    paid_by_bob = client.get(
        f"/api/v1/groups/{group_id}/expenses",
        params={"payer_id": str(bob.id)},
        headers=alice.headers,
    )
    assert [item["description"] for item in paid_by_bob.json()["data"]["items"]] == ["Taxi"]

    shared_with_bob = client.get(
        f"/api/v1/groups/{group_id}/expenses",
        params={"participant_id": str(bob.id)},
        headers=alice.headers,
    )
    assert {item["description"] for item in shared_with_bob.json()["data"]["items"]} == {
        "Dinner",
        "Museum",
    }


def test_exact_split_creation(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    payload = {
        "description": "Hotel",
        "amount_minor": 10_001,
        "category": "travel",
        "payer_allocations": [{"user_id": str(alice.id), "amount_minor": 10_001}],
        "split": {
            "method": "exact",
            "allocations": [
                {"user_id": str(alice.id), "amount_minor": 6_000},
                {"user_id": str(bob.id), "amount_minor": 4_001},
            ],
        },
    }

    status, body = create_expense(client, group_id, alice, payload)

    assert status == 201
    expense = body["data"]
    assert expense["split_method"] == "exact"
    amounts = {item["user_id"]: item["amount_minor"] for item in expense["allocations"]}
    assert amounts == {str(alice.id): 6_000, str(bob.id): 4_001}


def test_allocations_survive_membership_changes(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    _, body = create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob]),
    )
    expense_id = body["data"]["id"]

    client.delete(
        f"/api/v1/groups/{group_id}/members/{bob.id}",
        headers=alice.headers,
    )

    detail = client.get(f"/api/v1/expenses/{expense_id}", headers=alice.headers)
    bob_detail = client.get(f"/api/v1/expenses/{expense_id}", headers=bob.headers)

    assert detail.status_code == 200
    shares = {
        item["user_id"]: item["amount_minor"] for item in detail.json()["data"]["allocations"]
    }
    assert str(bob.id) in shares
    assert bob_detail.status_code == 404


def test_create_percentage_expense(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    payload = {
        "description": "Hotel",
        "amount_minor": 12_000,
        "category": "travel",
        "payer_allocations": [{"user_id": str(alice.id), "amount_minor": 12_000}],
        "split": {
            "method": "percentage",
            "allocations": [
                {"user_id": str(alice.id), "basis_points": 6000},
                {"user_id": str(bob.id), "basis_points": 4000},
            ],
        },
    }

    status, body = create_expense(client, group_id, alice, payload)

    assert status == 201
    expense = body["data"]
    assert expense["split_method"] == "percentage"
    amounts = {item["user_id"]: item["amount_minor"] for item in expense["allocations"]}
    assert amounts == {str(alice.id): 7_200, str(bob.id): 4_800}


def test_create_weighted_expense(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    payload = {
        "description": "Apartment",
        "amount_minor": 12_000,
        "category": "housing",
        "payer_allocations": [{"user_id": str(alice.id), "amount_minor": 12_000}],
        "split": {
            "method": "weighted",
            "allocations": [
                {"user_id": str(alice.id), "weight": 2},
                {"user_id": str(bob.id), "weight": 1},
            ],
        },
    }

    status, body = create_expense(client, group_id, alice, payload)

    assert status == 201
    expense = body["data"]
    assert expense["split_method"] == "weighted"
    amounts = {item["user_id"]: item["amount_minor"] for item in expense["allocations"]}
    assert amounts == {str(alice.id): 8_000, str(bob.id): 4_000}


def test_create_itemized_expense(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    payload = {
        "description": "Dinner",
        "amount_minor": 7_400,
        "category": "food_drink",
        "payer_allocations": [{"user_id": str(alice.id), "amount_minor": 7_400}],
        "split": {
            "method": "itemized",
            "items": [
                {
                    "description": "Paella",
                    "amount_minor": 4_200,
                    "participant_user_ids": [str(alice.id), str(bob.id)],
                },
                {
                    "description": "Wine",
                    "amount_minor": 3_200,
                    "participant_user_ids": [str(alice.id), str(bob.id)],
                },
            ],
        },
    }

    status, body = create_expense(client, group_id, alice, payload)

    assert status == 201
    expense = body["data"]
    assert expense["split_method"] == "itemized"
    amounts = {item["user_id"]: item["amount_minor"] for item in expense["allocations"]}
    assert amounts == {str(alice.id): 3_700, str(bob.id): 3_700}


def test_itemized_preview_rejects_item_total_mismatch(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    payload = {
        "description": "Dinner",
        "amount_minor": 7_400,
        "payer_allocations": [{"user_id": str(alice.id), "amount_minor": 7_400}],
        "split": {
            "method": "itemized",
            "items": [
                {
                    "description": "Paella",
                    "amount_minor": 4_200,
                    "participant_user_ids": [str(alice.id)],
                },
                {
                    "description": "Wine",
                    "amount_minor": 2_800,
                    "participant_user_ids": [str(alice.id)],
                },
            ],
        },
    }

    response = client.post(
        f"/api/v1/groups/{group_id}/expenses/preview",
        json=payload,
        headers=alice.headers,
    )

    assert response.status_code == 422
    error = response.json()["error"]
    assert any(
        detail["reason"] == "sum_mismatch" and detail["field"] == "split.items"
        for detail in error["details"]
    )


def test_percentage_preview_rejects_incomplete_total(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    payload = {
        "description": "Hotel",
        "amount_minor": 12_000,
        "payer_allocations": [{"user_id": str(alice.id), "amount_minor": 12_000}],
        "split": {
            "method": "percentage",
            "allocations": [
                {"user_id": str(alice.id), "basis_points": 5000},
                {"user_id": str(bob.id), "basis_points": 4000},
            ],
        },
    }

    response = client.post(
        f"/api/v1/groups/{group_id}/expenses/preview",
        json=payload,
        headers=alice.headers,
    )

    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert any(detail["reason"] == "sum_mismatch" for detail in details)
