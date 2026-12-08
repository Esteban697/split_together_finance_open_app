from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class RecapCategory(BaseModel):
    category: str
    percent: int


class RecapContributor(BaseModel):
    display_name: str
    amount_minor: int


class GroupForecastRead(BaseModel):
    status: Literal[
        "budget_only",
        "not_started",
        "insufficient_data",
        "on_track",
        "over_budget",
        "completed",
    ]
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


class GroupRecapRead(BaseModel):
    group_id: UUID
    currency: str
    generated_at: datetime
    archived: bool
    expense_count: int
    total_spend_minor: int
    period_start: date | None
    period_end: date | None
    top_category: RecapCategory | None
    top_contributor: RecapContributor | None
    settled: bool
    forecast: GroupForecastRead | None
    narrative: str | None
    narrative_source: Literal["ai"] | None
