import json
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.domain.group_icons import GROUP_ICON_EMOJIS, rule_group_icon
from app.services.ollama import GroupIconSuggestion, OllamaGroupIconSuggester
from tests.support import ApiUser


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


def create_group(
    client: TestClient,
    owner: ApiUser,
    *,
    name: str = "Lisbon Trip",
    description: str | None = "Weekend beach trip",
) -> str:
    response = client.post(
        "/api/v1/groups",
        json={"name": name, "description": description, "currency": "EUR"},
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


def test_rule_group_icon_matches_common_contexts() -> None:
    assert rule_group_icon("Lisbon Trip") == "✈️"
    assert rule_group_icon("Casa") == "🏠"
    assert rule_group_icon("Familia") == "👨‍👩‍👧‍👦"
    assert rule_group_icon("Random") == "👥"


def test_suggest_group_icon_uses_rules_when_ai_is_disabled(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)

    response = client.post(
        f"/api/v1/groups/{group_id}/icon/suggest",
        headers=alice.headers,
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data == {"icon": "🏖️", "source": "rules"}

    stored = client.get(f"/api/v1/groups/{group_id}", headers=alice.headers)
    assert stored.json()["data"]["icon"] == "🏖️"


def test_suggest_group_icon_uses_a_validated_ai_choice(
    client: TestClient,
    make_user: Callable[..., ApiUser],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    monkeypatch.setattr("app.services.group_icons.get_settings", llm_settings)
    monkeypatch.setattr(
        "app.services.group_icons.OllamaGroupIconSuggester.suggest",
        lambda self, name, description=None: GroupIconSuggestion(
            emoji="🏔️",
            confidence=0.9,
        ),
    )

    response = client.post(
        f"/api/v1/groups/{group_id}/icon/suggest",
        headers=alice.headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"] == {"icon": "🏔️", "source": "ai"}


def test_invalid_ai_choice_falls_back_to_rules(
    client: TestClient,
    make_user: Callable[..., ApiUser],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    monkeypatch.setattr("app.services.group_icons.get_settings", llm_settings)
    monkeypatch.setattr(
        "app.services.group_icons.OllamaGroupIconSuggester.suggest",
        lambda self, name, description=None: GroupIconSuggestion(
            emoji="💩",
            confidence=0.99,
        ),
    )

    response = client.post(
        f"/api/v1/groups/{group_id}/icon/suggest",
        headers=alice.headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"] == {"icon": "🏖️", "source": "rules"}


def test_ai_quota_falls_back_to_rules(
    client: TestClient,
    make_user: Callable[..., ApiUser],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    monkeypatch.setattr("app.services.group_icons.get_settings", llm_settings)
    monkeypatch.setattr(
        "app.services.group_icons.try_consume_ai_call",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "app.services.group_icons.OllamaGroupIconSuggester.suggest",
        lambda *args, **kwargs: pytest.fail("unexpected model call"),
    )

    response = client.post(
        f"/api/v1/groups/{group_id}/icon/suggest",
        headers=alice.headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"] == {"icon": "🏖️", "source": "rules"}


def test_non_admin_cannot_suggest_a_group_icon(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)

    response = client.post(
        f"/api/v1/groups/{group_id}/icon/suggest",
        headers=bob.headers,
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ADMIN_REQUIRED"


def test_archived_group_icon_is_read_only(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    archived = client.post(f"/api/v1/groups/{group_id}/archive", headers=alice.headers)
    assert archived.status_code == 200, archived.text

    response = client.post(
        f"/api/v1/groups/{group_id}/icon/suggest",
        headers=alice.headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "GROUP_ARCHIVED"


def test_changing_group_text_clears_an_auto_icon(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    suggested = client.post(
        f"/api/v1/groups/{group_id}/icon/suggest",
        headers=alice.headers,
    )
    assert suggested.json()["data"]["icon"] == "🏖️"

    response = client.patch(
        f"/api/v1/groups/{group_id}",
        json={"description": "Family dinner at home"},
        headers=alice.headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["icon"] is None


def test_ollama_group_icon_provider_parses_valid_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = json.dumps({"message": {"content": '{"emoji":"🏖️","confidence":0.9}'}}).encode()

    def fake_urlopen(http_request: Any, timeout: float) -> Any:
        return FakeResponse(payload)

    monkeypatch.setattr("app.services.ollama.request.urlopen", fake_urlopen)

    result = OllamaGroupIconSuggester(llm_settings()).suggest(
        "Weekend trip",
        "Beach house",
    )

    assert result == GroupIconSuggestion(emoji="🏖️", confidence=0.9)


def test_ollama_group_icon_provider_rejects_unlisted_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = json.dumps({"message": {"content": '{"emoji":"💩","confidence":0.9}'}}).encode()

    def fake_urlopen(http_request: Any, timeout: float) -> Any:
        return FakeResponse(payload)

    monkeypatch.setattr("app.services.ollama.request.urlopen", fake_urlopen)

    result = OllamaGroupIconSuggester(llm_settings()).suggest("Random")

    assert result is None


def test_group_icon_list_is_curated_and_unique() -> None:
    assert len(GROUP_ICON_EMOJIS) == len(set(GROUP_ICON_EMOJIS))
    assert "👥" in GROUP_ICON_EMOJIS


class FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload

    def read(self, size: int) -> bytes:
        return self.payload

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None
