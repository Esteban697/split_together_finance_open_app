from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

from tests.support import ApiUser
from tests.test_expenses import add_member, create_group


def equal_preset(name: str, participants: list[ApiUser]) -> dict[str, Any]:
    return {
        "name": name,
        "split": {
            "method": "equal",
            "participant_user_ids": [str(user.id) for user in participants],
        },
    }


def test_create_and_list_percentage_preset(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    payload = {
        "name": "60/40",
        "split": {
            "method": "percentage",
            "allocations": [
                {"user_id": str(alice.id), "basis_points": 6000},
                {"user_id": str(bob.id), "basis_points": 4000},
            ],
        },
    }

    created = client.post(
        f"/api/v1/groups/{group_id}/split-presets",
        json=payload,
        headers=alice.headers,
    )

    assert created.status_code == 201
    preset = created.json()["data"]
    assert preset["name"] == "60/40"
    assert preset["split"]["method"] == "percentage"
    basis_points = {
        item["user_id"]: item["basis_points"] for item in preset["split"]["allocations"]
    }
    assert basis_points == {str(alice.id): 6000, str(bob.id): 4000}

    listing = client.get(
        f"/api/v1/groups/{group_id}/split-presets",
        headers=bob.headers,
    )
    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()["data"]] == [preset["id"]]


def test_duplicate_preset_name_conflicts(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    payload = equal_preset("Everyone", [alice])

    first = client.post(
        f"/api/v1/groups/{group_id}/split-presets",
        json=payload,
        headers=alice.headers,
    )
    second = client.post(
        f"/api/v1/groups/{group_id}/split-presets",
        json=payload,
        headers=alice.headers,
    )

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "PRESET_EXISTS"


def test_percentage_preset_must_total_100_percent(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    payload = {
        "name": "Broken",
        "split": {
            "method": "percentage",
            "allocations": [
                {"user_id": str(alice.id), "basis_points": 5000},
                {"user_id": str(bob.id), "basis_points": 4000},
            ],
        },
    }

    response = client.post(
        f"/api/v1/groups/{group_id}/split-presets",
        json=payload,
        headers=alice.headers,
    )

    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert any(detail["reason"] == "sum_mismatch" for detail in details)


def test_preset_participants_must_be_members(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    carol = make_user("Carol")
    group_id = create_group(client, alice)

    response = client.post(
        f"/api/v1/groups/{group_id}/split-presets",
        json=equal_preset("Stranger", [alice, carol]),
        headers=alice.headers,
    )

    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert any(
        detail["reason"] == "not_a_member" and detail.get("user_id") == str(carol.id)
        for detail in details
    )


def test_non_member_cannot_manage_presets(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    carol = make_user("Carol")
    group_id = create_group(client, alice)

    listing = client.get(
        f"/api/v1/groups/{group_id}/split-presets",
        headers=carol.headers,
    )
    creating = client.post(
        f"/api/v1/groups/{group_id}/split-presets",
        json=equal_preset("Nope", [alice]),
        headers=carol.headers,
    )

    for response in (listing, creating):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "GROUP_NOT_FOUND"


def test_only_creator_or_admin_can_delete_preset(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    preset = client.post(
        f"/api/v1/groups/{group_id}/split-presets",
        json=equal_preset("Alex's preset", [alice]),
        headers=alice.headers,
    ).json()["data"]

    forbidden = client.delete(
        f"/api/v1/groups/{group_id}/split-presets/{preset['id']}",
        headers=bob.headers,
    )
    deleted = client.delete(
        f"/api/v1/groups/{group_id}/split-presets/{preset['id']}",
        headers=alice.headers,
    )

    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "PRESET_FORBIDDEN"
    assert deleted.status_code == 200

    listing = client.get(
        f"/api/v1/groups/{group_id}/split-presets",
        headers=alice.headers,
    )
    assert listing.json()["data"] == []


def test_member_can_create_preset(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)

    response = client.post(
        f"/api/v1/groups/{group_id}/split-presets",
        json=equal_preset("Bob's split", [alice, bob]),
        headers=bob.headers,
    )

    assert response.status_code == 201
    assert response.json()["data"]["created_by"] == str(bob.id)


def test_archived_group_rejects_preset_creation(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    client.post(f"/api/v1/groups/{group_id}/archive", headers=alice.headers)

    response = client.post(
        f"/api/v1/groups/{group_id}/split-presets",
        json=equal_preset("Late", [alice]),
        headers=alice.headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "GROUP_ARCHIVED"
