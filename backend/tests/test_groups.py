from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from tests.support import ApiUser


def create_group(
    client: TestClient,
    headers: dict[str, str],
    *,
    name: str = "Portugal Trip",
    description: str | None = "Weekend trip",
    currency: str = "eur",
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/groups",
        json={
            "name": name,
            "description": description,
            "currency": currency,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def invite_and_join(
    client: TestClient,
    admin_headers: dict[str, str],
    member_headers: dict[str, str],
    group_id: str,
) -> dict[str, Any]:
    invitation = client.post(
        f"/api/v1/groups/{group_id}/invitations",
        json={},
        headers=admin_headers,
    )
    assert invitation.status_code == 201, invitation.text
    token = invitation.json()["data"]["token"]

    accepted = client.post(
        "/api/v1/invitations/accept",
        json={"token": token},
        headers=member_headers,
    )
    assert accepted.status_code == 200, accepted.text
    return accepted.json()["data"]


def test_write_quota_denied_returns_429(
    client: TestClient,
    make_user: Callable[..., ApiUser],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alice = make_user("Alex")
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        daily_write_limit=1,
        _env_file=None,
    )
    monkeypatch.setattr("app.services.write_quota.get_settings", lambda: settings)

    first = client.post(
        "/api/v1/groups",
        json={"name": "First group", "currency": "EUR"},
        headers=alice.headers,
    )
    second = client.post(
        "/api/v1/groups",
        json={"name": "Second group", "currency": "EUR"},
        headers=alice.headers,
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "WRITE_QUOTA_EXCEEDED"


def test_create_group_makes_creator_admin(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")

    group = create_group(client, alice.headers)

    assert group["name"] == "Portugal Trip"
    assert group["currency"] == "EUR"
    assert group["my_role"] == "admin"
    assert group["member_count"] == 1
    assert group["archived_at"] is None


def test_group_list_is_scoped_to_membership(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")

    group = create_group(client, alice.headers)

    alice_list = client.get("/api/v1/groups", headers=alice.headers)
    bob_list = client.get("/api/v1/groups", headers=bob.headers)

    assert alice_list.status_code == 200
    assert [item["id"] for item in alice_list.json()["data"]] == [group["id"]]
    assert bob_list.json()["data"] == []


def test_non_member_cannot_see_group(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group = create_group(client, alice.headers)

    detail = client.get(f"/api/v1/groups/{group['id']}", headers=bob.headers)
    members = client.get(f"/api/v1/groups/{group['id']}/members", headers=bob.headers)

    assert detail.status_code == 404
    assert detail.json()["error"]["code"] == "GROUP_NOT_FOUND"
    assert members.status_code == 404


def test_group_budget_and_dates_round_trip(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    response = client.post(
        "/api/v1/groups",
        json={
            "name": "Budget Trip",
            "currency": "EUR",
            "budget_minor": 10_000,
            "start_date": "2026-12-01",
            "end_date": "2026-12-10",
        },
        headers=alice.headers,
    )
    assert response.status_code == 201, response.text
    group = response.json()["data"]
    assert group["budget_minor"] == 10_000
    assert group["start_date"] == "2026-12-01"
    assert group["end_date"] == "2026-12-10"

    updated = client.patch(
        f"/api/v1/groups/{group['id']}",
        json={"budget_minor": 20_000, "start_date": None, "end_date": None},
        headers=alice.headers,
    )
    assert updated.status_code == 200, updated.text
    updated_group = updated.json()["data"]
    assert updated_group["budget_minor"] == 20_000
    assert updated_group["start_date"] is None
    assert updated_group["end_date"] is None


def test_group_rejects_end_before_start(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    response = client.post(
        "/api/v1/groups",
        json={
            "name": "Invalid Dates",
            "currency": "EUR",
            "start_date": "2026-12-10",
            "end_date": "2026-12-01",
        },
        headers=alice.headers,
    )

    assert response.status_code == 422


def test_group_update_rejects_end_before_existing_start(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group = create_group(client, alice.headers)
    client.patch(
        f"/api/v1/groups/{group['id']}",
        json={"start_date": "2026-12-01", "end_date": "2026-12-10"},
        headers=alice.headers,
    )

    response = client.patch(
        f"/api/v1/groups/{group['id']}",
        json={"start_date": "2026-12-15"},
        headers=alice.headers,
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unknown_group_is_not_found(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")

    response = client.get(
        "/api/v1/groups/00000000-0000-0000-0000-000000000000",
        headers=alice.headers,
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "GROUP_NOT_FOUND"


def test_invitation_acceptance_adds_member(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group = create_group(client, alice.headers)

    accepted = invite_and_join(client, alice.headers, bob.headers, group["id"])

    assert accepted["group"]["member_count"] == 2
    assert accepted["member"]["user_id"] == str(bob.id)
    assert accepted["member"]["role"] == "member"

    bob_list = client.get("/api/v1/groups", headers=bob.headers)
    assert [item["id"] for item in bob_list.json()["data"]] == [group["id"]]

    detail = client.get(f"/api/v1/groups/{group['id']}", headers=bob.headers)
    assert detail.json()["data"]["my_role"] == "member"

    members = client.get(f"/api/v1/groups/{group['id']}/members", headers=bob.headers)
    names = [member["display_name"] for member in members.json()["data"]]
    assert names == ["Alex", "Bob"]


def test_member_cannot_administer_group(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group = create_group(client, alice.headers)
    invite_and_join(client, alice.headers, bob.headers, group["id"])

    patch = client.patch(
        f"/api/v1/groups/{group['id']}",
        json={"name": "Renamed"},
        headers=bob.headers,
    )
    archive = client.post(f"/api/v1/groups/{group['id']}/archive", headers=bob.headers)
    invite = client.post(
        f"/api/v1/groups/{group['id']}/invitations",
        json={},
        headers=bob.headers,
    )
    remove = client.delete(
        f"/api/v1/groups/{group['id']}/members/{alice.id}",
        headers=bob.headers,
    )

    for response in (patch, archive, invite, remove):
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "ADMIN_REQUIRED"


def test_admin_can_update_group_settings(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group = create_group(client, alice.headers)

    response = client.patch(
        f"/api/v1/groups/{group['id']}",
        json={
            "name": "Lisbon Trip",
            "description": None,
            "currency": "gbp",
            "icon": "beach",
        },
        headers=alice.headers,
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["name"] == "Lisbon Trip"
    assert data["description"] is None
    assert data["currency"] == "GBP"
    assert data["icon"] == "beach"


def test_archived_group_is_read_only_and_hidden(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group = create_group(client, alice.headers)

    archived = client.post(f"/api/v1/groups/{group['id']}/archive", headers=alice.headers)

    assert archived.status_code == 200
    assert archived.json()["data"]["archived_at"] is not None

    patch = client.patch(
        f"/api/v1/groups/{group['id']}",
        json={"name": "Nope"},
        headers=alice.headers,
    )
    invite = client.post(
        f"/api/v1/groups/{group['id']}/invitations",
        json={},
        headers=alice.headers,
    )
    assert patch.status_code == 409
    assert patch.json()["error"]["code"] == "GROUP_ARCHIVED"
    assert invite.status_code == 409

    listed = client.get("/api/v1/groups", headers=alice.headers)
    listed_with_archived = client.get(
        "/api/v1/groups?include_archived=true",
        headers=alice.headers,
    )
    assert listed.json()["data"] == []
    assert [item["id"] for item in listed_with_archived.json()["data"]] == [group["id"]]

    detail = client.get(f"/api/v1/groups/{group['id']}", headers=alice.headers)
    assert detail.status_code == 200


def test_admin_can_remove_member_who_loses_access(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group = create_group(client, alice.headers)
    invite_and_join(client, alice.headers, bob.headers, group["id"])

    removed = client.delete(
        f"/api/v1/groups/{group['id']}/members/{bob.id}",
        headers=alice.headers,
    )

    assert removed.status_code == 200
    assert removed.json()["data"]["status"] == "removed"

    bob_detail = client.get(f"/api/v1/groups/{group['id']}", headers=bob.headers)
    bob_list = client.get("/api/v1/groups", headers=bob.headers)
    assert bob_detail.status_code == 404
    assert bob_list.json()["data"] == []


def test_last_admin_cannot_be_removed(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group = create_group(client, alice.headers)

    response = client.delete(
        f"/api/v1/groups/{group['id']}/members/{alice.id}",
        headers=alice.headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "LAST_ADMIN"


def test_removing_member_keeps_historical_membership_row(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    from sqlalchemy import select

    from app.models import GroupMember

    alice = make_user("Alex")
    bob = make_user("Bob")
    group = create_group(client, alice.headers)
    invite_and_join(client, alice.headers, bob.headers, group["id"])

    client.delete(
        f"/api/v1/groups/{group['id']}/members/{bob.id}",
        headers=alice.headers,
    )

    with session_factory() as session:
        row = session.scalar(select(GroupMember).where(GroupMember.user_id == bob.id))
        assert row is not None
        assert row.status == "removed"
        assert row.left_at is not None
