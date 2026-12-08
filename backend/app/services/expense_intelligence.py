"""Advisory expense-entry intelligence.

Categories may use Ollama Cloud when explicitly enabled, but everything here
falls back to deterministic rules. Duplicates and split presets are always
deterministic. The model never calculates amounts or changes an expense.
"""

import json
import logging
import time
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utcnow
from app.domain.expenses import EXPENSE_CATEGORIES
from app.models import Expense, User
from app.schemas.agent import DuplicateCandidate
from app.schemas.expense_intelligence import (
    ExpensePresetSuggestion,
    ExpenseSuggestionRequest,
    ExpenseSuggestionsRead,
)
from app.services.ai_quota import try_consume_ai_call
from app.services.groups import require_membership
from app.services.ollama import CategorySuggestion, OllamaCategorySuggester
from app.services.presets import list_presets

logger = logging.getLogger("splittogether.intelligence")

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "food_drink": (
        "dinner",
        "lunch",
        "breakfast",
        "restaurant",
        "cafe",
        "coffee",
        "pizza",
        "bar",
        "beer",
        "cena",
        "comida",
        "desayuno",
        "almuerzo",
        "restaurante",
        "café",
        "cerveza",
    ),
    "groceries": (
        "grocery",
        "groceries",
        "supermarket",
        "market",
        "mercado",
        "supermercado",
        "despensa",
    ),
    "housing": (
        "rent",
        "house",
        "apartment",
        "hotel",
        "alquiler",
        "casa",
        "apartamento",
        "arriendo",
    ),
    "transportation": (
        "taxi",
        "uber",
        "bus",
        "train",
        "metro",
        "fuel",
        "gas",
        "parking",
        "transporte",
        "autobús",
        "tren",
        "gasolina",
        "estacionamiento",
        "parqueo",
    ),
    "travel": (
        "flight",
        "plane",
        "airport",
        "trip",
        "viaje",
        "vuelo",
        "avión",
        "aeropuerto",
    ),
    "shopping": (
        "shopping",
        "clothes",
        "shoes",
        "amazon",
        "compras",
        "ropa",
        "zapatos",
    ),
    "entertainment": (
        "movie",
        "cinema",
        "concert",
        "game",
        "netflix",
        "cine",
        "concierto",
        "juego",
    ),
    "health": (
        "pharmacy",
        "doctor",
        "medicine",
        "hospital",
        "farmacia",
        "médico",
        "medicina",
    ),
    "utilities": (
        "electricity",
        "water",
        "internet",
        "phone",
        "luz",
        "agua",
        "teléfono",
        "servicios",
    ),
}


def rule_category(description: str) -> CategorySuggestion | None:
    lowered = description.casefold()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(keyword.casefold() in lowered for keyword in keywords):
            return CategorySuggestion(category=category, confidence=0.55)
    return None


def find_duplicates(
    session: Session,
    group_id: UUID,
    amount_minor: int,
    expense_date: date | None,
    *,
    exclude_expense_id: UUID | None = None,
    limit: int = 5,
) -> list[DuplicateCandidate]:
    target_date = expense_date or utcnow().date()
    statement = select(Expense).where(
        Expense.group_id == group_id,
        Expense.deleted_at.is_(None),
        Expense.amount_minor == amount_minor,
        Expense.expense_date >= target_date - timedelta(days=1),
        Expense.expense_date <= target_date + timedelta(days=1),
    )
    if exclude_expense_id is not None:
        statement = statement.where(Expense.id != exclude_expense_id)
    rows = session.scalars(statement.order_by(Expense.created_at.desc()).limit(limit)).all()
    return [
        DuplicateCandidate(
            id=expense.id,
            description=expense.description,
            amount_minor=expense.amount_minor,
            currency=expense.currency,
            expense_date=expense.expense_date,
        )
        for expense in rows
    ]


def get_expense_suggestions(
    session: Session,
    group_id: UUID,
    user: User,
    data: ExpenseSuggestionRequest,
) -> ExpenseSuggestionsRead:
    started = time.perf_counter()
    group, _ = require_membership(session, group_id, user)
    settings = get_settings()
    suggestion: CategorySuggestion | None = None
    source: Literal["ai", "rules"] | None = None
    ai_quota_limited = False

    if settings.intelligence_llm_enabled:
        if try_consume_ai_call(session, user, "expense_suggestion"):
            suggestion = OllamaCategorySuggester(settings).suggest(data.description)
            if (
                suggestion is not None
                and suggestion.category in EXPENSE_CATEGORIES
                and suggestion.confidence >= 0.5
            ):
                source = "ai"
            else:
                suggestion = None
        else:
            ai_quota_limited = True
    if suggestion is None:
        suggestion = rule_category(data.description)
        if suggestion is not None:
            source = "rules"

    duplicates = (
        find_duplicates(
            session,
            group.id,
            data.amount_minor,
            data.expense_date,
            exclude_expense_id=data.expense_id,
        )
        if data.amount_minor is not None
        else []
    )
    presets = [
        ExpensePresetSuggestion(id=preset.id, name=preset.name, split=preset.split)
        for preset in list_presets(session, group.id, user)[:5]
    ]

    logger.info(
        json.dumps(
            {
                "event": "intelligence_run",
                "feature": "expense_suggestions",
                "source": source or "none",
                "ai_enabled": settings.intelligence_llm_enabled,
                "ai_fallback": (settings.intelligence_llm_enabled and source != "ai"),
                "ai_quota_limited": ai_quota_limited,
                "category_suggested": suggestion is not None,
                "duplicate_count": len(duplicates),
                "preset_count": len(presets),
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            },
            separators=(",", ":"),
        )
    )

    return ExpenseSuggestionsRead(
        category=suggestion.category if suggestion is not None else None,
        confidence=suggestion.confidence if suggestion is not None else None,
        source=source,
        duplicates=duplicates,
        presets=presets,
    )
