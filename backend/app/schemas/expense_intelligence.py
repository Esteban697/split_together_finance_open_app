from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.agent import DuplicateCandidate
from app.schemas.expense import SplitIn


class ExpenseSuggestionRequest(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    amount_minor: int | None = Field(default=None, gt=0, le=10**15)
    expense_date: date | None = None
    expense_id: UUID | None = None

    @field_validator("description", mode="before")
    @classmethod
    def strip_description(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ExpensePresetSuggestion(BaseModel):
    id: UUID
    name: str
    split: SplitIn


class ExpenseSuggestionsRead(BaseModel):
    category: str | None
    confidence: float | None
    source: Literal["ai", "rules"] | None
    duplicates: list[DuplicateCandidate]
    presets: list[ExpensePresetSuggestion]
