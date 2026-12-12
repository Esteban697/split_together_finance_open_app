from collections.abc import Callable
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient

from app.models import GroupMember
from tests.support import ApiUser


def ensure_user(client: TestClient, user: ApiUser) -> None:
    response = client.get("/api/v1/me", headers=user.headers)
    assert response.status_code == 200, response.text


def create_group(client: TestClient, owner: ApiUser) -> str:
    response = client.post(
        "/api/v1/groups",
        json={"name": "Family", "currency": "EUR"},
        headers=owner.headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]["id"]


def invite(
    client: TestClient,
    group_id: str,
    admin: ApiUser,
    invited_user_id: UUID,
) -> dict[str, Any]:
    response = client.post(
        f"/api/v1/groups/{group_id}/invitees",
        json={"user_id": str(invited_user_id)},
        headers=admin.headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def my_invitations(client: TestClient, user: ApiUser) -> list[dict[str, Any]]:
    response = client.get("/api/v1/me/invitations", headers=user.headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_admin_searches_invites_and_recipient_accepts(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob", email="bob@example.com")
    ensure_user(client, alice)
    ensure_user(client, bob)
    group_id = create_group(client, alice)

    search = client.get(
        f"/api/v1/groups/{group_id}/invite-candidates",
        params={"q": "Bo"},
        headers=alice.headers,
    )
    assert search.status_code == 200, search.text
    candidates = search.json()["data"]
    assert [candidate["display_name"] for candidate in candidates] == ["Bob"]
    assert candidates[0]["email_hint"] == "b***@example.com"

    created = invite(client, group_id, alice, bob.id)
    assert created["status"] == "pending"
    assert created["invited_user_id"] == str(bob.id)

    after_invite = client.get(
        f"/api/v1/groups/{group_id}/invite-candidates",
        params={"q": "Bo"},
        headers=alice.headers,
    )
    assert after_invite.json()["data"] == []

    pending = my_invitations(client, bob)
    assert len(pending) == 1
    assert pending[0]["group_name"] == "Family"
    assert pending[0]["invited_by_display_name"] == "Alex"

    accepted = client.post(
        f"/api/v1/me/invitations/{pending[0]['id']}/accept",
        headers=bob.headers,
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["data"]["member"]["role"] == "member"
    assert accepted.json()["data"]["group"]["member_count"] == 2

    joined = client.get(f"/api/v1/groups/{group_id}", headers=bob.headers)
    assert joined.status_code == 200

    assert my_invitations(client, bob) == []
    admin_pending = client.get(
        f"/api/v1/groups/{group_id}/invitees",
        headers=alice.headers,
    )
    assert admin_pending.json()["data"] == []


def test_recipient_can_decline_and_be_reinvited(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    ensure_user(client, alice)
    ensure_user(client, bob)
    group_id = create_group(client, alice)
    invited = invite(client, group_id, alice, bob.id)

    declined = client.post(
        f"/api/v1/me/invitations/{invited['id']}/decline",
        headers=bob.headers,
    )
    assert declined.status_code == 200, declined.text
    assert declined.json()["data"]["status"] == "declined"
    assert my_invitations(client, bob) == []

    reinvited = invite(client, group_id, alice, bob.id)
    assert reinvited["status"] == "pending"
    assert len(my_invitations(client, bob)) == 1


def test_duplicate_self_and_active_member_are_rejected(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    ensure_user(client, alice)
    ensure_user(client, bob)
    group_id = create_group(client, alice)

    self_invite = client.post(
        f"/api/v1/groups/{group_id}/invitees",
        json={"user_id": str(alice.id)},
        headers=alice.headers,
    )
    assert self_invite.status_code == 422

    invite(client, group_id, alice, bob.id)
    duplicate = client.post(
        f"/api/v1/groups/{group_id}/invitees",
        json={"user_id": str(bob.id)},
        headers=alice.headers,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "INVITATION_EXISTS"

    pending = my_invitations(client, bob)
    accepted = client.post(
        f"/api/v1/me/invitations/{pending[0]['id']}/accept",
        headers=bob.headers,
    )
    assert accepted.status_code == 200

    active = client.post(
        f"/api/v1/groups/{group_id}/invitees",
        json={"user_id": str(bob.id)},
        headers=alice.headers,
    )
    assert active.status_code == 409
    assert active.json()["error"]["code"] == "ALREADY_MEMBER"


def test_non_admin_and_non_member_cannot_search_or_invite(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    carol = make_user("Carol")
    ensure_user(client, alice)
    ensure_user(client, bob)
    ensure_user(client, carol)
    group_id = create_group(client, alice)
    pending = invite(client, group_id, alice, bob.id)
    client.post(
        f"/api/v1/me/invitations/{pending['id']}/accept",
        headers=bob.headers,
    )

    member_search = client.get(
        f"/api/v1/groups/{group_id}/invite-candidates",
        params={"q": "Carol"},
        headers=bob.headers,
    )
    assert member_search.status_code == 403
    assert member_search.json()["error"]["code"] == "ADMIN_REQUIRED"

    outsider_search = client.get(
        f"/api/v1/groups/{group_id}/invite-candidates",
        params={"q": "Carol"},
        headers=carol.headers,
    )
    assert outsider_search.status_code == 404

    outsider_invite = client.post(
        f"/api/v1/groups/{group_id}/invitees",
        json={"user_id": str(carol.id)},
        headers=bob.headers,
    )
    assert outsider_invite.status_code == 403


def test_wrong_user_cannot_accept_or_decline(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    carol = make_user("Carol")
    ensure_user(client, alice)
    ensure_user(client, bob)
    ensure_user(client, carol)
    group_id = create_group(client, alice)
    invited = invite(client, group_id, alice, bob.id)

    accept = client.post(
        f"/api/v1/me/invitations/{invited['id']}/accept",
        headers=carol.headers,
    )
    decline = client.post(
        f"/api/v1/me/invitations/{invited['id']}/decline",
        headers=carol.headers,
    )
    assert accept.status_code == 404
    assert decline.status_code == 404


def test_admin_can_list_and_revoke_pending_invites(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    ensure_user(client, alice)
    ensure_user(client, bob)
    group_id = create_group(client, alice)
    invited = invite(client, group_id, alice, bob.id)

    listed = client.get(
        f"/api/v1/groups/{group_id}/invitees",
        headers=alice.headers,
    )
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["data"]] == [invited["id"]]

    revoked = client.delete(
        f"/api/v1/groups/{group_id}/invitees/{invited['id']}",
        headers=alice.headers,
    )
    assert revoked.status_code == 200
    assert revoked.json()["data"]["status"] == "revoked"
    assert my_invitations(client, bob) == []

    reinvited = invite(client, group_id, alice, bob.id)
    assert reinvited["status"] == "pending"


def test_archived_group_blocks_new_invites_and_acceptance(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    ensure_user(client, alice)
    ensure_user(client, bob)
    group_id = create_group(client, alice)
    invited = invite(client, group_id, alice, bob.id)

    client.post(f"/api/v1/groups/{group_id}/archive", headers=alice.headers)

    blocked_invite = client.post(
        f"/api/v1/groups/{group_id}/invitees",
        json={"user_id": str(bob.id)},
        headers=alice.headers,
    )
    assert blocked_invite.status_code == 409
    assert blocked_invite.json()["error"]["code"] == "GROUP_ARCHIVED"
    assert my_invitations(client, bob) == []

    blocked_accept = client.post(
        f"/api/v1/me/invitations/{invited['id']}/accept",
        headers=bob.headers,
    )
    assert blocked_accept.status_code == 409
    assert blocked_accept.json()["error"]["code"] == "GROUP_ARCHIVED"


def test_removed_admin_rejoins_as_regular_member(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    ensure_user(client, alice)
    ensure_user(client, bob)
    group_id = create_group(client, alice)
    invited = invite(client, group_id, alice, bob.id)
    client.post(
        f"/api/v1/me/invitations/{invited['id']}/accept",
        headers=bob.headers,
    )

    with session_factory() as session:
        membership = session.get(GroupMember, (UUID(group_id), bob.id))
        assert membership is not None
        membership.role = "admin"
        session.commit()

    removed = client.delete(
        f"/api/v1/groups/{group_id}/members/{bob.id}",
        headers=alice.headers,
    )
    assert removed.status_code == 200

    reinvited = invite(client, group_id, alice, bob.id)
    pending = my_invitations(client, bob)
    assert pending[0]["id"] == reinvited["id"]
    accepted = client.post(
        f"/api/v1/me/invitations/{pending[0]['id']}/accept",
        headers=bob.headers,
    )
    assert accepted.status_code == 200
    assert accepted.json()["data"]["member"]["role"] == "member"


def test_exact_email_search_and_minimum_length(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob", email="bob@example.com")
    ensure_user(client, alice)
    ensure_user(client, bob)
    group_id = create_group(client, alice)

    exact = client.get(
        f"/api/v1/groups/{group_id}/invite-candidates",
        params={"q": "bob@example.com"},
        headers=alice.headers,
    )
    assert exact.status_code == 200
    assert exact.json()["data"][0]["email_hint"] == "bob@example.com"

    too_short = client.get(
        f"/api/v1/groups/{group_id}/invite-candidates",
        params={"q": "b"},
        headers=alice.headers,
    )
    assert too_short.status_code == 422
