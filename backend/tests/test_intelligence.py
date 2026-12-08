from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from tests.support import ApiUser


def create_group(client: TestClient, owner: ApiUser) -> str:
    response = client.post(
        "/api/v1/groups",
        json={"name": "Intelligence Trip", "currency": "EUR"},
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
    participants: list[ApiUser],
    payer: ApiUser,
    category: str,
    description: str,
    expense_date: date,
) -> None:
    response = client.post(
        f"/api/v1/groups/{group_id}/expenses",
        json={
            "description": description,
            "amount_minor": amount_minor,
            "currency": "EUR",
            "category": category,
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


def get_intelligence(client: TestClient, group_id: str, user: ApiUser) -> dict[str, Any]:
    response = client.get(
        f"/api/v1/groups/{group_id}/intelligence",
        headers=user.headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def get_recap(client: TestClient, group_id: str, user: ApiUser) -> dict[str, Any]:
    response = client.get(
        f"/api/v1/groups/{group_id}/recap",
        headers=user.headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_empty_group_is_settled_with_no_insights(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)

    data = get_intelligence(client, group_id, alice)

    assert data["group_id"] == group_id
    assert data["currency"] == "EUR"
    assert data["pulse"] == {
        "state": "settled",
        "last_activity": None,
        "expense_count": 0,
        "total_spend_minor": 0,
        "settled": True,
        "budget_status": None,
        "budget_percent_used": None,
        "budget_remaining_minor": None,
    }
    assert data["insights"] == []


def test_non_member_cannot_read_intelligence(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)

    response = client.get(
        f"/api/v1/groups/{group_id}/intelligence",
        headers=bob.headers,
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "GROUP_NOT_FOUND"


def test_active_group_returns_deterministic_insights(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    today = date.today()

    create_expense(
        client,
        group_id,
        alice,
        amount_minor=1000,
        participants=[alice, bob],
        payer=alice,
        category="food_drink",
        description="Dinner",
        expense_date=today,
    )
    create_expense(
        client,
        group_id,
        bob,
        amount_minor=500,
        participants=[alice, bob],
        payer=bob,
        category="groceries",
        description="Groceries",
        expense_date=today,
    )

    data = get_intelligence(client, group_id, alice)

    assert data["pulse"]["state"] == "active"
    assert data["pulse"]["expense_count"] == 2
    assert data["pulse"]["total_spend_minor"] == 1500
    assert data["pulse"]["settled"] is False
    assert data["pulse"]["last_activity"] == today.isoformat()

    insights = {item["kind"]: item["params"] for item in data["insights"]}
    assert insights["category_mix"] == {"category": "food_drink", "percent": 67}
    assert insights["largest_expense"] == {
        "description": "Dinner",
        "amount_minor": 1000,
    }
    assert insights["top_contributor"] == {
        "display_name": "Alex",
        "amount_minor": 1000,
    }


def test_self_only_expense_is_settled(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    create_expense(
        client,
        group_id,
        alice,
        amount_minor=1000,
        participants=[alice],
        payer=alice,
        category="food_drink",
        description="Solo lunch",
        expense_date=date.today(),
    )

    data = get_intelligence(client, group_id, alice)

    assert data["pulse"]["state"] == "settled"
    assert data["pulse"]["settled"] is True
    assert data["pulse"]["expense_count"] == 1
    assert data["pulse"]["total_spend_minor"] == 1000


def test_pulse_includes_budget_status(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    today = date.today()
    client.patch(
        f"/api/v1/groups/{group_id}",
        json={
            "budget_minor": 10_000,
            "start_date": (today - timedelta(days=4)).isoformat(),
            "end_date": (today + timedelta(days=5)).isoformat(),
        },
        headers=alice.headers,
    )
    create_expense(
        client,
        group_id,
        alice,
        amount_minor=5_000,
        participants=[alice],
        payer=alice,
        category="food_drink",
        description="Budget dinner",
        expense_date=today,
    )

    data = get_intelligence(client, group_id, alice)

    assert data["pulse"]["budget_status"] == "on_track"
    assert data["pulse"]["budget_percent_used"] == 50
    assert data["pulse"]["budget_remaining_minor"] == 5_000


def test_archived_group_reports_archived_even_with_open_balance(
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
        amount_minor=1000,
        participants=[alice, bob],
        payer=alice,
        category="food_drink",
        description="Dinner",
        expense_date=date.today(),
    )
    archive = client.post(
        f"/api/v1/groups/{group_id}/archive",
        headers=alice.headers,
    )
    assert archive.status_code == 200, archive.text

    data = get_intelligence(client, group_id, alice)

    assert data["pulse"]["state"] == "archived"
    assert data["pulse"]["settled"] is False


def test_old_activity_with_open_balance_is_quiet(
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
        amount_minor=1000,
        participants=[alice, bob],
        payer=alice,
        category="food_drink",
        description="Old dinner",
        expense_date=date.today() - timedelta(days=60),
    )

    data = get_intelligence(client, group_id, alice)

    assert data["pulse"]["state"] == "quiet"
    assert data["pulse"]["settled"] is False


def test_mid_window_activity_is_open_balance(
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
        amount_minor=1000,
        participants=[alice, bob],
        payer=alice,
        category="food_drink",
        description="Recent dinner",
        expense_date=date.today() - timedelta(days=15),
    )

    data = get_intelligence(client, group_id, alice)

    assert data["pulse"]["state"] == "open_balance"
    assert data["pulse"]["settled"] is False


def test_recap_summarizes_group_facts(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    first_day = date.today() - timedelta(days=2)
    create_expense(
        client,
        group_id,
        alice,
        amount_minor=1000,
        participants=[alice, bob],
        payer=alice,
        category="food_drink",
        description="Dinner",
        expense_date=first_day,
    )
    create_expense(
        client,
        group_id,
        bob,
        amount_minor=500,
        participants=[alice, bob],
        payer=bob,
        category="groceries",
        description="Groceries",
        expense_date=date.today(),
    )

    data = get_recap(client, group_id, alice)

    assert data["archived"] is False
    assert data["expense_count"] == 2
    assert data["total_spend_minor"] == 1500
    assert data["period_start"] == first_day.isoformat()
    assert data["period_end"] == date.today().isoformat()
    assert data["top_category"] == {"category": "food_drink", "percent": 67}
    assert data["top_contributor"] == {"display_name": "Alex", "amount_minor": 1000}
    assert data["settled"] is False
    assert data["narrative"] is None
    assert data["narrative_source"] is None


def test_recap_can_add_a_qualitative_ai_narrative(
    client: TestClient,
    make_user: Callable[..., ApiUser],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)
    add_member(client, alice, bob, group_id)
    create_expense(
        client,
        group_id,
        alice,
        amount_minor=1000,
        participants=[alice, bob],
        payer=alice,
        category="food_drink",
        description="Dinner",
        expense_date=date.today(),
    )
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        intelligence_llm_enabled=True,
        ollama_model="test-model",
        ollama_api_key=SecretStr("test-key"),
        _env_file=None,
    )
    monkeypatch.setattr("app.services.recap.get_settings", lambda: settings)
    captured_facts: dict[str, object] = {}

    def fake_suggest(self: object, facts: dict[str, object], language: str) -> str:
        captured_facts.update(facts)
        return (
            "Food and drink shaped this group's spending, and the group still has an open balance."
            if language == "en"
            else (
                "La comida y la bebida marcaron los gastos del grupo, y aún hay un saldo pendiente."
            )
        )

    monkeypatch.setattr(
        "app.services.recap.OllamaRecapSuggester.suggest",
        fake_suggest,
    )

    response = client.get(
        f"/api/v1/groups/{group_id}/recap?language=es",
        headers=alice.headers,
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["narrative_source"] == "ai"
    assert "comida" in data["narrative"].lower()
    assert "top_contributor" not in captured_facts
    assert "Alex" not in captured_facts.values()


def test_recap_skips_ai_when_quota_is_exhausted(
    client: TestClient,
    make_user: Callable[..., ApiUser],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    create_expense(
        client,
        group_id,
        alice,
        amount_minor=1000,
        participants=[alice],
        payer=alice,
        category="food_drink",
        description="Dinner",
        expense_date=date.today(),
    )
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        intelligence_llm_enabled=True,
        ollama_model="test-model",
        ollama_api_key=SecretStr("test-key"),
        _env_file=None,
    )
    monkeypatch.setattr("app.services.recap.get_settings", lambda: settings)
    monkeypatch.setattr(
        "app.services.recap.try_consume_ai_call",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "app.services.recap.OllamaRecapSuggester.suggest",
        lambda self, facts, language: pytest.fail("unexpected model call"),
    )

    data = get_recap(client, group_id, alice)

    assert data["narrative"] is None
    assert data["narrative_source"] is None


def test_empty_group_recap_is_explicit(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)

    data = get_recap(client, group_id, alice)

    assert data["expense_count"] == 0
    assert data["total_spend_minor"] == 0
    assert data["period_start"] is None
    assert data["period_end"] is None
    assert data["top_category"] is None
    assert data["top_contributor"] is None
    assert data["settled"] is True
    assert data["forecast"] is None
    assert data["narrative"] is None
    assert data["narrative_source"] is None


def test_recap_includes_a_deterministic_budget_forecast(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    today = date.today()
    updated = client.patch(
        f"/api/v1/groups/{group_id}",
        json={
            "budget_minor": 10_000,
            "start_date": (today - timedelta(days=4)).isoformat(),
            "end_date": (today + timedelta(days=5)).isoformat(),
        },
        headers=alice.headers,
    )
    assert updated.status_code == 200, updated.text
    create_expense(
        client,
        group_id,
        alice,
        amount_minor=5_000,
        participants=[alice],
        payer=alice,
        category="food_drink",
        description="Budget dinner",
        expense_date=today,
    )

    data = get_recap(client, group_id, alice)

    assert data["forecast"]["status"] == "on_track"
    assert data["forecast"]["budget_minor"] == 10_000
    assert data["forecast"]["spent_minor"] == 5_000
    assert data["forecast"]["remaining_minor"] == 5_000
    assert data["forecast"]["percent_used"] == 50
    assert data["forecast"]["elapsed_days"] == 5
    assert data["forecast"]["total_days"] == 10
    assert data["forecast"]["projected_total_minor"] == 10_000
    assert data["forecast"]["projected_over_under_minor"] == 0


def test_recap_budget_without_dates_is_budget_only(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    group_id = create_group(client, alice)
    updated = client.patch(
        f"/api/v1/groups/{group_id}",
        json={"budget_minor": 10_000},
        headers=alice.headers,
    )
    assert updated.status_code == 200, updated.text
    create_expense(
        client,
        group_id,
        alice,
        amount_minor=2_000,
        participants=[alice],
        payer=alice,
        category="food_drink",
        description="Budget lunch",
        expense_date=date.today(),
    )

    data = get_recap(client, group_id, alice)

    assert data["forecast"]["status"] == "budget_only"
    assert data["forecast"]["percent_used"] == 20
    assert data["forecast"]["projected_total_minor"] is None


def test_non_member_cannot_read_recap(
    client: TestClient,
    make_user: Callable[..., ApiUser],
) -> None:
    alice = make_user("Alex")
    bob = make_user("Bob")
    group_id = create_group(client, alice)

    response = client.get(
        f"/api/v1/groups/{group_id}/recap",
        headers=bob.headers,
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "GROUP_NOT_FOUND"
