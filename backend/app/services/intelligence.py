"""Deterministic group intelligence: pulse state and factual insights.

No model calls and no writes live here. Financial values come from the existing
expense and balance services; this module only aggregates and explains them.
"""

from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.domain.forecast import calculate_forecast
from app.models import Expense, ExpensePayer, Group, Settlement, User
from app.schemas.intelligence import (
    GroupInsightRead,
    GroupIntelligenceRead,
    GroupPulseRead,
    PulseState,
)
from app.services.balances import net_balances
from app.services.groups import require_membership

ACTIVE_WINDOW_DAYS = 7
OPEN_BALANCE_WINDOW_DAYS = 30


def _pulse_state(
    group: Group,
    *,
    settled: bool,
    last_activity: date | None,
    today: date,
) -> PulseState:
    if group.archived_at is not None:
        return "archived"
    if settled:
        return "settled"
    if last_activity is None:
        return "quiet"
    if last_activity >= today - timedelta(days=ACTIVE_WINDOW_DAYS):
        return "active"
    if last_activity >= today - timedelta(days=OPEN_BALANCE_WINDOW_DAYS):
        return "open_balance"
    return "quiet"


def _category_insight(
    session: Session,
    group_id: UUID,
    total_spend_minor: int,
) -> GroupInsightRead | None:
    if total_spend_minor <= 0:
        return None
    rows = session.execute(
        select(
            Expense.category,
            func.sum(Expense.amount_minor).label("amount_minor"),
        )
        .where(
            Expense.group_id == group_id,
            Expense.deleted_at.is_(None),
        )
        .group_by(Expense.category)
    ).all()
    if not rows:
        return None
    category, amount_minor = sorted(
        rows,
        key=lambda row: (-int(row.amount_minor), row.category),
    )[0]
    percent = max(0, min(100, round(int(amount_minor) * 100 / total_spend_minor)))
    return GroupInsightRead(
        kind="category_mix",
        params={"category": category, "percent": percent},
    )


def _largest_expense_insight(
    session: Session,
    group_id: UUID,
) -> GroupInsightRead | None:
    largest = session.scalar(
        select(Expense)
        .where(
            Expense.group_id == group_id,
            Expense.deleted_at.is_(None),
        )
        .order_by(Expense.amount_minor.desc(), Expense.created_at.desc(), Expense.id.desc())
        .limit(1)
    )
    if largest is None:
        return None
    return GroupInsightRead(
        kind="largest_expense",
        params={
            "description": largest.description,
            "amount_minor": largest.amount_minor,
        },
    )


def _top_contributor_insight(
    session: Session,
    group_id: UUID,
) -> GroupInsightRead | None:
    rows = session.execute(
        select(
            User.display_name,
            func.sum(ExpensePayer.amount_minor).label("amount_minor"),
        )
        .join(ExpensePayer, ExpensePayer.user_id == User.id)
        .join(Expense, Expense.id == ExpensePayer.expense_id)
        .where(
            Expense.group_id == group_id,
            Expense.deleted_at.is_(None),
        )
        .group_by(User.id, User.display_name)
    ).all()
    if not rows:
        return None
    display_name, amount_minor = sorted(
        rows,
        key=lambda row: (-int(row.amount_minor), row.display_name.lower(), row.display_name),
    )[0]
    return GroupInsightRead(
        kind="top_contributor",
        params={
            "display_name": display_name,
            "amount_minor": int(amount_minor),
        },
    )


def get_group_intelligence(
    session: Session,
    group_id: UUID,
    user: User,
    *,
    today: date | None = None,
) -> GroupIntelligenceRead:
    group, _ = require_membership(session, group_id, user)
    current_date = today or utcnow().date()

    expense_count, total_spend_minor = session.execute(
        select(
            func.count(Expense.id),
            func.coalesce(func.sum(Expense.amount_minor), 0),
        ).where(
            Expense.group_id == group.id,
            Expense.deleted_at.is_(None),
        )
    ).one()
    expense_count = int(expense_count)
    total_spend_minor = int(total_spend_minor)

    balances = net_balances(session, group.id)
    settled = all(amount == 0 for amount in balances.values())

    expense_last = session.scalar(
        select(func.max(Expense.expense_date)).where(
            Expense.group_id == group.id,
            Expense.deleted_at.is_(None),
        )
    )
    settlement_last = session.scalar(
        select(func.max(Settlement.settlement_date)).where(Settlement.group_id == group.id)
    )
    activity_dates = [value for value in (expense_last, settlement_last) if value is not None]
    last_activity = max(activity_dates) if activity_dates else None

    insights = [
        insight
        for insight in (
            _category_insight(session, group.id, total_spend_minor),
            _largest_expense_insight(session, group.id),
            _top_contributor_insight(session, group.id),
        )
        if insight is not None
    ]

    forecast = calculate_forecast(
        budget_minor=group.budget_minor,
        spent_minor=total_spend_minor,
        start_date=group.start_date,
        end_date=group.end_date,
        today=current_date,
    )

    return GroupIntelligenceRead(
        group_id=group.id,
        currency=group.currency,
        generated_at=utcnow(),
        pulse=GroupPulseRead(
            state=_pulse_state(
                group,
                settled=settled,
                last_activity=last_activity,
                today=current_date,
            ),
            last_activity=last_activity,
            expense_count=expense_count,
            total_spend_minor=total_spend_minor,
            settled=settled,
            budget_status=forecast.status if forecast is not None else None,
            budget_percent_used=forecast.percent_used if forecast is not None else None,
            budget_remaining_minor=(forecast.remaining_minor if forecast is not None else None),
        ),
        insights=insights,
    )
