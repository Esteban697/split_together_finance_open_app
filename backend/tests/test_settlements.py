from collections.abc import Callable
from datetime import date
from typing import Any

from fastapi.testclient import TestClient

from tests.support import ApiUser
from tests.test_expenses import (
    add_member,
    create_expense,
    create_group,
    expense_payload,
)


def get_balances(
    client: TestClient,
    group_id: str,
    user: ApiUser,
) -> dict[str, Any]:
    response = client.get(f"/api/v1/groups/{group_id}/balances", headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def get_suggestions(
    client: TestClient,
    group_id: str,
    user: ApiUser,
) -> dict[str, Any]:
    response = client.get(
        f"/api/v1/groups/{group_id}/settlements/suggestions",
        headers=user.headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def record_settlement(
    client: TestClient,
    group_id: str,
    actor: ApiUser,
    *,
    from_user: ApiUser,
    to_user: ApiUser,
    amount_minor: int,
    notes: str | None = None,
) -> tuple[int, dict[str, Any]]:
    payload: dict[str, Any] = {
        "from_user_id": str(from_user.id),
        "to_user_id": str(to_user.id),
        "amount_minor": amount_minor,
    }
    if notes is not None:
        payload["notes"] = notes
    response = client.post(
        f"/api/v1/groups/{group_id}/settlements",
        json=payload,
        headers=actor.headers,
    )
    return response.status_code, response.json()


def balances_by_user(data: dict[str, Any]) -> dict[str, int]:
    return {member["user_id"]: member["net_minor"] for member in data["members"]}


def test_balances_after_equal_expense(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    status, _ = create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob], amount_minor=10_000),
    )
    assert status == 201

    data = get_balances(client, group_id, alice)

    assert data["currency"] == "EUR"
    assert data["total_minor"] == 0
    assert balances_by_user(data) == {
        str(alice.id): 5_000,
        str(bob.id): -5_000,
    }
    statuses = {member["user_id"]: member["status"] for member in data["members"]}
    assert statuses == {str(alice.id): "active", str(bob.id): "active"}


def test_suggestions_use_optimized_deterministic_plan(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob], amount_minor=10_000),
    )

    data = get_suggestions(client, group_id, bob)

    assert data["total_minor"] == 5_000
    assert data["strategy"] == "optimized"
    assert data["greedy_transfer_count"] == 1
    assert len(data["suggestions"]) == 1
    suggestion = data["suggestions"][0]
    assert suggestion["from_user_id"] == str(bob.id)
    assert suggestion["to_user_id"] == str(alice.id)
    assert suggestion["amount_minor"] == 5_000
    assert suggestion["from_display_name"] == "Bob"
    assert suggestion["to_display_name"] == "Alex"


def test_settlement_clears_balances_and_suggestions(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob], amount_minor=10_000),
    )

    status, body = record_settlement(
        client,
        group_id,
        alice,
        from_user=bob,
        to_user=alice,
        amount_minor=5_000,
        notes="Bizum",
    )

    assert status == 201
    settlement = body["data"]
    assert settlement["from_user_id"] == str(bob.id)
    assert settlement["to_user_id"] == str(alice.id)
    assert settlement["amount_minor"] == 5_000
    assert settlement["currency"] == "EUR"
    assert settlement["notes"] == "Bizum"
    assert settlement["settlement_date"] == date.today().isoformat()

    balances = get_balances(client, group_id, alice)
    assert all(member["net_minor"] == 0 for member in balances["members"])
    assert balances["total_minor"] == 0
    assert get_suggestions(client, group_id, alice)["suggestions"] == []


def test_settlement_cannot_exceed_outstanding_debt(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob], amount_minor=10_000),
    )

    status, body = record_settlement(
        client,
        group_id,
        alice,
        from_user=bob,
        to_user=alice,
        amount_minor=5_001,
    )

    assert status == 422
    details = body["error"]["details"]
    assert any(detail["reason"] == "exceeds_outstanding" for detail in details)


def test_settlement_requires_distinct_members(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice], amount_minor=1_000),
    )

    status, body = record_settlement(
        client,
        group_id,
        alice,
        from_user=alice,
        to_user=alice,
        amount_minor=100,
    )

    assert status == 422
    details = body["error"]["details"]
    assert any(detail["reason"] == "same_member" for detail in details)


def test_settlement_recipient_must_have_credit(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    carol = make_user("Carol")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    add_member(client, alice, carol, group_id)
    create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob], amount_minor=10_000),
    )

    status, body = record_settlement(
        client,
        group_id,
        alice,
        from_user=bob,
        to_user=carol,
        amount_minor=1_000,
    )

    assert status == 422
    details = body["error"]["details"]
    assert any(detail["reason"] == "no_outstanding_credit" for detail in details)


def test_non_member_cannot_read_or_record_settlements(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    carol = make_user("Carol")
    group_id = create_group(client, alice)
    create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice], amount_minor=1_000),
    )

    responses = [
        client.get(f"/api/v1/groups/{group_id}/balances", headers=carol.headers),
        client.get(
            f"/api/v1/groups/{group_id}/settlements/suggestions",
            headers=carol.headers,
        ),
        client.get(
            f"/api/v1/groups/{group_id}/settlements",
            headers=carol.headers,
        ),
        client.post(
            f"/api/v1/groups/{group_id}/settlements",
            json={
                "from_user_id": str(alice.id),
                "to_user_id": str(carol.id),
                "amount_minor": 100,
            },
            headers=carol.headers,
        ),
    ]

    for response in responses:
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "GROUP_NOT_FOUND"


def test_archived_group_keeps_balances_readable_but_blocks_settlements(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob], amount_minor=10_000),
    )
    client.post(f"/api/v1/groups/{group_id}/archive", headers=alice.headers)

    balances = client.get(
        f"/api/v1/groups/{group_id}/balances",
        headers=alice.headers,
    )
    settlement_status, body = record_settlement(
        client,
        group_id,
        alice,
        from_user=bob,
        to_user=alice,
        amount_minor=5_000,
    )

    assert balances.status_code == 200
    assert settlement_status == 409
    assert body["error"]["code"] == "GROUP_ARCHIVED"


def test_soft_deleted_expenses_do_not_affect_balances(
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
        expense_payload(owner=alice, participants=[alice, bob], amount_minor=10_000),
    )
    client.delete(f"/api/v1/expenses/{body['data']['id']}", headers=alice.headers)

    data = get_balances(client, group_id, alice)

    assert balances_by_user(data) == {str(alice.id): 0, str(bob.id): 0}
    assert data["total_minor"] == 0


def test_removed_member_balance_is_retained_and_settleable(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob], amount_minor=10_000),
    )
    client.delete(
        f"/api/v1/groups/{group_id}/members/{bob.id}",
        headers=alice.headers,
    )

    balances = get_balances(client, group_id, alice)
    bob_entry = next(member for member in balances["members"] if member["user_id"] == str(bob.id))
    assert bob_entry["net_minor"] == -5_000
    assert bob_entry["status"] == "removed"
    assert balances["total_minor"] == 0

    suggestions = get_suggestions(client, group_id, alice)
    assert suggestions["suggestions"][0]["from_user_id"] == str(bob.id)

    status, _ = record_settlement(
        client,
        group_id,
        alice,
        from_user=bob,
        to_user=alice,
        amount_minor=5_000,
    )
    assert status == 201

    after = get_balances(client, group_id, alice)
    assert all(member["net_minor"] == 0 for member in after["members"])
    assert after["total_minor"] == 0


def test_settlement_history_is_paginated_newest_first(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)

    create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob], amount_minor=10_000),
    )
    record_settlement(
        client,
        group_id,
        alice,
        from_user=bob,
        to_user=alice,
        amount_minor=5_000,
    )
    create_expense(
        client,
        group_id,
        alice,
        expense_payload(owner=alice, participants=[alice, bob], amount_minor=20_000),
    )
    record_settlement(
        client,
        group_id,
        alice,
        from_user=bob,
        to_user=alice,
        amount_minor=10_000,
    )

    first_page = client.get(
        f"/api/v1/groups/{group_id}/settlements",
        params={"limit": 1},
        headers=alice.headers,
    )
    first_data = first_page.json()["data"]
    assert len(first_data["items"]) == 1
    assert first_data["items"][0]["amount_minor"] == 10_000
    assert first_data["next_cursor"] is not None

    second_page = client.get(
        f"/api/v1/groups/{group_id}/settlements",
        params={"limit": 1, "cursor": first_data["next_cursor"]},
        headers=alice.headers,
    )
    second_data = second_page.json()["data"]
    assert [item["amount_minor"] for item in second_data["items"]] == [5_000]
    assert second_data["next_cursor"] is None
    assert second_data["items"][0]["from_display_name"] == "Bob"
    assert second_data["items"][0]["to_display_name"] == "Alex"
