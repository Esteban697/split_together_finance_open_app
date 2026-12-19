from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class MemberBalance(BaseModel):
    user_id: UUID
    display_name: str
    avatar_color: str | None
    status: str
    net_minor: int


class GroupBalances(BaseModel):
    group_id: UUID
    currency: str
    members: list[MemberBalance]
    total_minor: int


class SettlementSuggestion(BaseModel):
    from_user_id: UUID
    from_display_name: str
    to_user_id: UUID
    to_display_name: str
    amount_minor: int


class SettlementSuggestions(BaseModel):
    group_id: UUID
    currency: str
    suggestions: list[SettlementSuggestion]
    total_minor: int
    strategy: Literal["optimized", "greedy"]
    greedy_transfer_count: int


class SettlementCreate(BaseModel):
    from_user_id: UUID
    to_user_id: UUID
    amount_minor: int = Field(gt=0, le=10**15)
    settlement_date: date | None = None
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("notes", mode="before")
    @classmethod
    def clean_notes(cls, value: object) -> object:
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        return value.strip() or None


class SettlementRead(BaseModel):
    id: UUID
    group_id: UUID
    from_user_id: UUID
    from_display_name: str
    to_user_id: UUID
    to_display_name: str
    amount_minor: int
    currency: str
    settlement_date: date
    notes: str | None
    created_by: UUID
    created_at: datetime


class SettlementPage(BaseModel):
    items: list[SettlementRead]
    next_cursor: str | None
