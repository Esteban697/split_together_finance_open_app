"""Deterministic budget progress and spending forecast.

Forecasts are advisory. They use integer minor units and simple elapsed-time
arithmetic; an LLM must never calculate or replace these values.
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

ForecastStatus = Literal[
    "budget_only",
    "not_started",
    "insufficient_data",
    "on_track",
    "over_budget",
    "completed",
]


@dataclass(frozen=True, slots=True)
class ForecastResult:
    status: ForecastStatus
    budget_minor: int
    spent_minor: int
    remaining_minor: int
    percent_used: int
    start_date: date | None
    end_date: date | None
    elapsed_days: int | None
    total_days: int | None
    average_daily_minor: int | None
    projected_total_minor: int | None
    projected_over_under_minor: int | None


def calculate_forecast(
    *,
    budget_minor: int | None,
    spent_minor: int,
    start_date: date | None,
    end_date: date | None,
    today: date,
) -> ForecastResult | None:
    if budget_minor is None or budget_minor <= 0:
        return None

    spent_minor = max(0, spent_minor)
    remaining_minor = budget_minor - spent_minor
    percent_used = (spent_minor * 100 + budget_minor // 2) // budget_minor

    if start_date is None or end_date is None:
        return ForecastResult(
            status="budget_only",
            budget_minor=budget_minor,
            spent_minor=spent_minor,
            remaining_minor=remaining_minor,
            percent_used=percent_used,
            start_date=start_date,
            end_date=end_date,
            elapsed_days=None,
            total_days=None,
            average_daily_minor=None,
            projected_total_minor=None,
            projected_over_under_minor=None,
        )

    if end_date < start_date:
        raise ValueError("End date must be on or after start date.")

    total_days = (end_date - start_date).days + 1
    if today < start_date:
        return ForecastResult(
            status="not_started",
            budget_minor=budget_minor,
            spent_minor=spent_minor,
            remaining_minor=remaining_minor,
            percent_used=percent_used,
            start_date=start_date,
            end_date=end_date,
            elapsed_days=0,
            total_days=total_days,
            average_daily_minor=None,
            projected_total_minor=None,
            projected_over_under_minor=None,
        )

    if today >= end_date:
        projected_total = spent_minor
        projected_over_under = projected_total - budget_minor
        return ForecastResult(
            status="completed",
            budget_minor=budget_minor,
            spent_minor=spent_minor,
            remaining_minor=remaining_minor,
            percent_used=percent_used,
            start_date=start_date,
            end_date=end_date,
            elapsed_days=total_days,
            total_days=total_days,
            average_daily_minor=spent_minor // total_days,
            projected_total_minor=projected_total,
            projected_over_under_minor=projected_over_under,
        )

    elapsed_days = (today - start_date).days + 1
    if spent_minor <= 0:
        return ForecastResult(
            status="insufficient_data",
            budget_minor=budget_minor,
            spent_minor=spent_minor,
            remaining_minor=remaining_minor,
            percent_used=percent_used,
            start_date=start_date,
            end_date=end_date,
            elapsed_days=elapsed_days,
            total_days=total_days,
            average_daily_minor=None,
            projected_total_minor=None,
            projected_over_under_minor=None,
        )

    projected_total = spent_minor * total_days // elapsed_days
    projected_over_under = projected_total - budget_minor
    return ForecastResult(
        status="over_budget" if projected_over_under > 0 else "on_track",
        budget_minor=budget_minor,
        spent_minor=spent_minor,
        remaining_minor=remaining_minor,
        percent_used=percent_used,
        start_date=start_date,
        end_date=end_date,
        elapsed_days=elapsed_days,
        total_days=total_days,
        average_daily_minor=spent_minor // elapsed_days,
        projected_total_minor=projected_total,
        projected_over_under_minor=projected_over_under,
    )
