from collections.abc import Callable

from fastapi.testclient import TestClient

from tests.support import ApiUser


def test_patch_me_updates_profile(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    user = make_user("Sam")

    response = client.patch(
        "/api/v1/me",
        json={"display_name": "  Sam S.  ", "default_currency": "usd"},
        headers=user.headers,
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["display_name"] == "Sam S."
    assert data["default_currency"] == "USD"


def test_profile_display_name_is_not_overwritten_by_token(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    user = make_user("Alex")

    client.patch(
        "/api/v1/me",
        json={"display_name": "Alexandra"},
        headers=user.headers,
    )
    response = client.get("/api/v1/me", headers=user.headers)

    assert response.json()["data"]["display_name"] == "Alexandra"


def test_patch_me_rejects_invalid_currency(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    user = make_user()

    response = client.patch(
        "/api/v1/me",
        json={"default_currency": "EURO"},
        headers=user.headers,
    )

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert any(detail["field"].endswith("default_currency") for detail in error["details"])


def test_patch_me_rejects_blank_display_name(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    user = make_user()

    response = client.patch(
        "/api/v1/me",
        json={"display_name": "   "},
        headers=user.headers,
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
