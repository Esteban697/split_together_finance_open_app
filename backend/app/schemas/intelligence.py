from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

PulseState = Literal["archived", "settled", "active", "open_balance", "quiet"]
InsightKind = Literal["category_mix", "largest_expense", "top_contributor"]


class GroupPulseRead(BaseModel):
    state: PulseState
    last_activity: date | None
    expense_count: int
    total_spend_minor: int
    settled: bool


class GroupInsightRead(BaseModel):
    kind: InsightKind
    params: dict[str, str | int] = Field(default_factory=dict)


class GroupIntelligenceRead(BaseModel):
    group_id: UUID
    currency: str
    generated_at: datetime
    pulse: GroupPulseRead
    insights: list[GroupInsightRead]
