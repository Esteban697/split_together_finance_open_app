import json
from collections.abc import Callable
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.services.ollama import CategorySuggestion, OllamaCategorySuggester
from tests.support import ApiUser


class FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        return self.payload


def llm_settings() -> Settings:
    return Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        intelligence_llm_enabled=True,
        ollama_model="test-model",
        ollama_api_key=SecretStr("test-key"),
        _env_file=None,
    )


def create_group(client: TestClient, owner: ApiUser) -> str:
    response = client.post(
        "/api/v1/groups",
        json={"name": "Suggestions Trip", "currency": "EUR"},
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


def create_expense(
    client: TestClient,
    group_id: str,
    user: ApiUser,
    *,
    amount_minor: int,
    description: str,
    expense_date: date,
) -> dict[str, Any]:
    response = client.post(
        f"/api/v1/groups/{group_id}/expenses",
        json={
            "description": description,
            "amount_minor": amount_minor,
            "currency": "EUR",
            "category": "other",
            "expense_date": expense_date.isoformat(),
            "payer_allocations": [{"user_id": str(user.id), "amount_minor": amount_minor}],
            "split": {
                "method": "equal",
                "participant_user_ids": [str(user.id)],
            },
        },
        headers=user.headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def suggestions(
    client: TestClient,
    group_id: str,
    user: ApiUser,
    *,
    description: str = "Dinner at Casa Pepe",
    amount_minor: int | None = 1000,
    expense_date: date | None = None,
    expense_id: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"description": description}
    if amount_minor is not None:
        body["amount_minor"] = amount_minor
    if expense_date is not None:
        body["expense_date"] = expense_date.isoformat()
    if expense_id is not None:
        body["expense_id"] = expense_id
    response = client.post(
        f"/api/v1/groups/{group_id}/expenses/suggestions",
        json=body,
        headers=user.headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_rules_suggest_category_and_return_no_duplicates(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)

    data = suggestions(client, group_id, alice)

    assert data["category"] == "food_drink"
    assert data["confidence"] == 0.55
    assert data["source"] == "rules"
    assert data["duplicates"] == []
    assert data["presets"] == []


def test_suggestions_include_duplicate_candidates(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    today = date.today()
    expense = create_expense(
        client,
        group_id,
        alice,
        amount_minor=1000,
        description="Dinner",
        expense_date=today,
    )

    data = suggestions(client, group_id, alice, expense_date=today)

    assert data["duplicates"] == [
        {
            "id": expense["id"],
            "description": "Dinner",
            "amount_minor": 1000,
            "currency": "EUR",
            "expense_date": today.isoformat(),
        }
    ]


def test_suggestions_exclude_the_expense_being_edited(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    today = date.today()
    expense = create_expense(
        client,
        group_id,
        alice,
        amount_minor=1000,
        description="Dinner",
        expense_date=today,
    )

    data = suggestions(
        client,
        group_id,
        alice,
        expense_date=today,
        expense_id=expense["id"],
    )

    assert data["duplicates"] == []


def test_suggestions_include_group_presets(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    preset_response = client.post(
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
    assert preset_response.status_code == 201, preset_response.text
    preset = preset_response.json()["data"]

    data = suggestions(client, group_id, alice)

    assert data["presets"] == [
        {
            "id": preset["id"],
            "name": "60/40",
            "split": preset["split"],
        }
    ]


def test_non_member_cannot_request_suggestions(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)

    response = client.post(
        f"/api/v1/groups/{group_id}/expenses/suggestions",
        json={"description": "Dinner"},
        headers=bob.headers,
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "GROUP_NOT_FOUND"


def test_ai_quota_falls_back_to_rules(
    client: TestClient,
    make_user: Callable[..., ApiUser],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    settings = llm_settings()
    monkeypatch.setattr("app.services.expense_intelligence.get_settings", lambda: settings)
    monkeypatch.setattr(
        "app.services.expense_intelligence.try_consume_ai_call",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "app.services.expense_intelligence.OllamaCategorySuggester.suggest",
        lambda self, description: pytest.fail("unexpected model call"),
    )

    data = suggestions(client, group_id, alice, description="Flight to Madrid")

    assert data["source"] == "rules"
    assert data["category"] == "travel"


def test_ai_suggestion_is_validated_and_used(
    client: TestClient,
    make_user: Callable[..., ApiUser],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        intelligence_llm_enabled=True,
        ollama_model="test-model",
        ollama_api_key=SecretStr("test-key"),
        _env_file=None,
    )
    monkeypatch.setattr("app.services.expense_intelligence.get_settings", lambda: settings)
    monkeypatch.setattr(
        "app.services.expense_intelligence.OllamaCategorySuggester.suggest",
        lambda self, description: CategorySuggestion(category="travel", confidence=0.91),
    )

    data = suggestions(client, group_id, alice, description="Flight to Madrid")

    assert data["category"] == "travel"
    assert data["confidence"] == 0.91
    assert data["source"] == "ai"


def test_invalid_ai_category_falls_back_to_rules(
    client: TestClient,
    make_user: Callable[..., ApiUser],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        intelligence_llm_enabled=True,
        ollama_model="test-model",
        ollama_api_key=SecretStr("test-key"),
        _env_file=None,
    )
    monkeypatch.setattr("app.services.expense_intelligence.get_settings", lambda: settings)
    monkeypatch.setattr(
        "app.services.expense_intelligence.OllamaCategorySuggester.suggest",
        lambda self, description: CategorySuggestion(
            category="not_a_category",
            confidence=0.99,
        ),
    )

    data = suggestions(client, group_id, alice, description="Taxi to the airport")

    assert data["category"] == "transportation"
    assert data["source"] == "rules"


def test_ollama_provider_parses_a_valid_json_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = json.dumps(
        {"message": {"content": '{"category":"travel","confidence":0.9}'}}
    ).encode()
    monkeypatch.setattr(
        "app.services.ollama.request.urlopen",
        lambda http_request, timeout: FakeResponse(payload),
    )

    result = OllamaCategorySuggester(llm_settings()).suggest("Flight to Madrid")

    assert result == CategorySuggestion(category="travel", confidence=0.9)


def test_ollama_provider_returns_none_for_invalid_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = json.dumps({"message": {"content": "not json"}}).encode()
    monkeypatch.setattr(
        "app.services.ollama.request.urlopen",
        lambda http_request, timeout: FakeResponse(payload),
    )

    result = OllamaCategorySuggester(llm_settings()).suggest("Flight to Madrid")

    assert result is None
