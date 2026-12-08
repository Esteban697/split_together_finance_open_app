"""Group recap: a deterministic summary plus optional qualitative AI wording."""

import json
import logging
import time
from dataclasses import asdict
from typing import Literal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utcnow
from app.domain.forecast import calculate_forecast
from app.models import Expense, User
from app.schemas.recap import (
    GroupForecastRead,
    GroupRecapRead,
    RecapCategory,
    RecapContributor,
)
from app.services.ai_quota import try_consume_ai_call
from app.services.groups import require_membership
from app.services.intelligence import get_group_intelligence
from app.services.ollama import OllamaRecapSuggester

logger = logging.getLogger("splittogether.intelligence")

CATEGORY_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "food_drink": "Food & drink",
        "groceries": "Groceries",
        "housing": "Housing",
        "transportation": "Transportation",
        "travel": "Travel",
        "shopping": "Shopping",
        "entertainment": "Entertainment",
        "health": "Health",
        "utilities": "Utilities",
        "other": "Other",
    },
    "es": {
        "food_drink": "Comida y bebida",
        "groceries": "Supermercado",
        "housing": "Vivienda",
        "transportation": "Transporte",
        "travel": "Viajes",
        "shopping": "Compras",
        "entertainment": "Entretenimiento",
        "health": "Salud",
        "utilities": "Servicios",
        "other": "Otros",
    },
}

STATE_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "archived": "Archived",
        "settled": "Settled up",
        "active": "Active",
        "open_balance": "Open balance",
        "quiet": "Quiet",
    },
    "es": {
        "archived": "Archivado",
        "settled": "Todo saldado",
        "active": "Activo",
        "open_balance": "Saldo pendiente",
        "quiet": "Sin actividad",
    },
}

FORECAST_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "budget_only": "Budget only",
        "not_started": "Not started",
        "insufficient_data": "Not enough spending data",
        "on_track": "On track",
        "over_budget": "Over budget",
        "completed": "Completed",
    },
    "es": {
        "budget_only": "Solo presupuesto",
        "not_started": "Sin comenzar",
        "insufficient_data": "Datos de gasto insuficientes",
        "on_track": "Dentro del presupuesto",
        "over_budget": "Sobre el presupuesto",
        "completed": "Finalizado",
    },
}


def get_group_recap(
    session: Session,
    group_id: UUID,
    user: User,
    *,
    language: Literal["en", "es"] = "en",
) -> GroupRecapRead:
    started = time.perf_counter()
    group, _ = require_membership(session, group_id, user)
    settings = get_settings()
    intelligence = get_group_intelligence(session, group_id, user)
    group_id = intelligence.group_id

    period_start, period_end = session.execute(
        select(
            func.min(Expense.expense_date),
            func.max(Expense.expense_date),
        ).where(
            Expense.group_id == group_id,
            Expense.deleted_at.is_(None),
        )
    ).one()

    category_insight = next(
        (insight for insight in intelligence.insights if insight.kind == "category_mix"),
        None,
    )
    contributor_insight = next(
        (insight for insight in intelligence.insights if insight.kind == "top_contributor"),
        None,
    )

    top_category = None
    if category_insight is not None:
        category = category_insight.params.get("category")
        percent = category_insight.params.get("percent")
        if isinstance(category, str) and isinstance(percent, int):
            top_category = RecapCategory(category=category, percent=percent)

    top_contributor = None
    if contributor_insight is not None:
        display_name = contributor_insight.params.get("display_name")
        amount_minor = contributor_insight.params.get("amount_minor")
        if isinstance(display_name, str) and isinstance(amount_minor, int):
            top_contributor = RecapContributor(
                display_name=display_name,
                amount_minor=amount_minor,
            )

    forecast_result = calculate_forecast(
        budget_minor=group.budget_minor,
        spent_minor=intelligence.pulse.total_spend_minor,
        start_date=group.start_date,
        end_date=group.end_date,
        today=utcnow().date(),
    )
    forecast = GroupForecastRead(**asdict(forecast_result)) if forecast_result is not None else None

    narrative = None
    ai_quota_limited = False
    if intelligence.pulse.expense_count > 0 and settings.intelligence_llm_enabled:
        if try_consume_ai_call(session, user, "group_recap"):
            facts = {
                "state": STATE_LABELS[language][intelligence.pulse.state],
                "top_category": (
                    CATEGORY_LABELS[language].get(
                        top_category.category,
                        top_category.category,
                    )
                    if top_category is not None
                    else None
                ),
                "settled": intelligence.pulse.settled,
            }
            if intelligence.pulse.state == "archived":
                facts["archived"] = True
            if forecast is not None:
                facts["budget_status"] = FORECAST_LABELS[language][forecast.status]
            narrative = OllamaRecapSuggester(settings).suggest(facts, language)
        else:
            ai_quota_limited = True

    result = GroupRecapRead(
        group_id=group_id,
        currency=intelligence.currency,
        generated_at=utcnow(),
        archived=intelligence.pulse.state == "archived",
        expense_count=intelligence.pulse.expense_count,
        total_spend_minor=intelligence.pulse.total_spend_minor,
        period_start=period_start,
        period_end=period_end,
        top_category=top_category,
        top_contributor=top_contributor,
        settled=intelligence.pulse.settled,
        forecast=forecast,
        narrative=narrative,
        narrative_source="ai" if narrative is not None else None,
    )
    logger.info(
        json.dumps(
            {
                "event": "intelligence_run",
                "feature": "group_recap",
                "source": result.narrative_source or "none",
                "ai_enabled": settings.intelligence_llm_enabled,
                "ai_fallback": (
                    settings.intelligence_llm_enabled
                    and narrative is None
                    and intelligence.pulse.expense_count > 0
                ),
                "ai_quota_limited": ai_quota_limited,
                "expense_count": result.expense_count,
                "has_budget": result.forecast is not None,
                "budget_status": (result.forecast.status if result.forecast is not None else None),
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            },
            separators=(",", ":"),
        )
    )
    return result
