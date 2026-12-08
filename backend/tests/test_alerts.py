from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient

from tests.support import ApiUser


def create_group(
    client: TestClient,
    owner: ApiUser,
    *,
    budget_minor: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> str:
    body: dict[str, Any] = {"name": "Alerts Trip", "currency": "EUR"}
    if budget_minor is not None:
        body["budget_minor"] = budget_minor
    if start_date is not None:
        body["start_date"] = start_date.isoformat()
    if end_date is not None:
        body["end_date"] = end_date.isoformat()
    response = client.post("/api/v1/groups", json=body, headers=owner.headers)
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


def create_expense(
    client: TestClient,
    group_id: str,
    user: ApiUser,
    *,
    amount_minor: int,
    participants: list[ApiUser],
    payer: ApiUser,
    expense_date: date,
    description: str = "Expense",
) -> None:
    response = client.post(
        f"/api/v1/groups/{group_id}/expenses",
        json={
            "description": description,
            "amount_minor": amount_minor,
            "currency": "EUR",
            "category": "other",
            "expense_date": expense_date.isoformat(),
            "payer_allocations": [{"user_id": str(payer.id), "amount_minor": amount_minor}],
            "split": {
                "method": "equal",
                "participant_user_ids": [str(member.id) for member in participants],
            },
        },
        headers=user.headers,
    )
    assert response.status_code == 201, response.text


def get_alerts(
    client: TestClient,
    user: ApiUser,
    *,
    since: datetime | None = None,
) -> list[dict[str, Any]]:
    params = {}
    if since is not None:
        params["since"] = since.isoformat()
    response = client.get("/api/v1/alerts", params=params, headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_alerts_include_over_budget_and_period_ending(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    today = date.today()
    group_id = create_group(
        client,
        alice,
        budget_minor=10_000,
        start_date=today - timedelta(days=4),
        end_date=today + timedelta(days=2),
    )
    create_expense(
        client,
        group_id,
        alice,
        amount_minor=12_000,
        participants=[alice],
        payer=alice,
        expense_date=today,
        description="Large dinner",
    )

    alerts = get_alerts(client, alice)
    by_type = {alert["type"]: alert for alert in alerts}

    assert by_type["over_budget"]["severity"] == "warning"
    assert by_type["over_budget"]["params"]["over_minor"] > 0
    assert by_type["budget_period_ending"]["params"]["days"] == 2


def test_alerts_include_inactive_open_balance(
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
        amount_minor=10_000,
        participants=[alice, bob],
        payer=alice,
        expense_date=date.today() - timedelta(days=60),
        description="Old dinner",
    )

    alerts = get_alerts(client, alice)

    inactive = next(alert for alert in alerts if alert["type"] == "inactive_open_balance")
    assert inactive["params"]["days"] >= 60


def test_alerts_include_new_activity_since_timestamp(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    since = datetime.now(UTC) - timedelta(seconds=5)
    create_expense(
        client,
        group_id,
        alice,
        amount_minor=1_000,
        participants=[alice],
        payer=alice,
        expense_date=date.today(),
    )

    alerts = get_alerts(client, alice, since=since)

    activity = next(alert for alert in alerts if alert["type"] == "new_activity")
    assert activity["params"]["count"] == 1


def test_alerts_are_scoped_to_membership(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    create_group(client, alice, budget_minor=1_000)

    assert get_alerts(client, bob) == []
