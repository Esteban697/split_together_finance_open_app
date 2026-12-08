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
    narrative: str | None
    narrative_source: Literal["ai"] | None
