import hashlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models import Invitation
from tests.support import ApiUser


def create_group(
    client: TestClient,
    headers: dict[str, str],
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/groups",
        json={"name": "Portugal Trip", "currency": "EUR"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def invite(
    client: TestClient,
    headers: dict[str, str],
    group_id: str,
    *,
    expires_in_days: int | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {}
    if expires_in_days is not None:
        body["expires_in_days"] = expires_in_days
    response = client.post(
        f"/api/v1/groups/{group_id}/invitations",
        json=body,
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def test_invitation_token_is_hashed_at_rest(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group = create_group(client, alice.headers)

    created = invite(client, alice.headers, group["id"])

    assert created["token"]
    assert created["accept_path"].endswith(f"/invitations/{created['token']}/accept")

    with session_factory() as session:
        stored = session.scalar(select(Invitation))
        assert stored is not None
        assert stored.token_hash != created["token"]
        assert stored.token_hash == hashlib.sha256(created["token"].encode("utf-8")).hexdigest()


def test_accepting_invitation_twice_conflicts(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group = create_group(client, alice.headers)
    created = invite(client, alice.headers, group["id"])

    first = client.post(
        f"/api/v1/invitations/{created['token']}/accept",
        headers=bob.headers,
    )
    second = client.post(
        f"/api/v1/invitations/{created['token']}/accept",
        headers=bob.headers,
    )

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "INVITATION_ALREADY_USED"


def test_expired_invitation_is_rejected(
    client: TestClient,
    session_factory: Any,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group = create_group(client, alice.headers)
    created = invite(client, alice.headers, group["id"])

    with session_factory() as session:
        stored = session.scalar(select(Invitation))
        assert stored is not None
        stored.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        session.commit()

    response = client.post(
        f"/api/v1/invitations/{created['token']}/accept",
        headers=bob.headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVITATION_EXPIRED"


def test_revoked_invitation_is_rejected(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group = create_group(client, alice.headers)
    created = invite(client, alice.headers, group["id"])

    revoked = client.delete(
        f"/api/v1/groups/{group['id']}/invitations/{created['id']}",
        headers=alice.headers,
    )
    response = client.post(
        f"/api/v1/invitations/{created['token']}/accept",
        headers=bob.headers,
    )

    assert revoked.status_code == 200
    assert revoked.json()["data"]["revoked_at"] is not None
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVITATION_REVOKED"


def test_revoking_twice_is_idempotent(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group = create_group(client, alice.headers)
    created = invite(client, alice.headers, group["id"])

    first = client.delete(
        f"/api/v1/groups/{group['id']}/invitations/{created['id']}",
        headers=alice.headers,
    )
    second = client.delete(
        f"/api/v1/groups/{group['id']}/invitations/{created['id']}",
        headers=alice.headers,
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["data"]["revoked_at"] == second.json()["data"]["revoked_at"]


def test_unknown_invitation_token_is_not_found(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    bob = make_user("Bob")

    response = client.post(
        "/api/v1/invitations/not-a-real-token/accept",
        headers=bob.headers,
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "INVITATION_NOT_FOUND"


def test_invitation_expiry_cap_is_enforced(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group = create_group(client, alice.headers)

    response = client.post(
        f"/api/v1/groups/{group['id']}/invitations",
        json={"expires_in_days": 60},
        headers=alice.headers,
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_archived_group_rejects_invitation_acceptance(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group = create_group(client, alice.headers)
    created = invite(client, alice.headers, group["id"])

    client.post(f"/api/v1/groups/{group['id']}/archive", headers=alice.headers)
    response = client.post(
        f"/api/v1/invitations/{created['token']}/accept",
        headers=bob.headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "GROUP_ARCHIVED"


def test_removed_member_can_rejoin_with_new_invitation(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group = create_group(client, alice.headers)

    first = invite(client, alice.headers, group["id"])
    client.post(f"/api/v1/invitations/{first['token']}/accept", headers=bob.headers)
    client.delete(
        f"/api/v1/groups/{group['id']}/members/{bob.id}",
        headers=alice.headers,
    )

    second = invite(client, alice.headers, group["id"])
    rejoined = client.post(
        f"/api/v1/invitations/{second['token']}/accept",
        headers=bob.headers,
    )

    assert rejoined.status_code == 200
    assert rejoined.json()["data"]["member"]["role"] == "member"
    assert rejoined.json()["data"]["group"]["member_count"] == 2
