from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from app.schemas.expense import ExpenseCreate, ExpensePreview, SplitIn


class AgentUser(BaseModel):
    id: UUID
    display_name: str
    default_currency: str


class AgentMember(BaseModel):
    id: UUID
    name: str


class AgentPreset(BaseModel):
    id: UUID
    name: str
    split: SplitIn


class AgentGroup(BaseModel):
    id: UUID
    name: str
    currency: str
    members: list[AgentMember]
    presets: list[AgentPreset]


class AgentContext(BaseModel):
    telegram_linked_user: AgentUser
    groups: list[AgentGroup]


class ExpenseDraftCreate(BaseModel):
    group_id: UUID
    expense: ExpenseCreate
    receipt_extraction: dict[str, Any] | None = None
    source: dict[str, Any] | None = None


class DuplicateCandidate(BaseModel):
    id: UUID
    description: str
    amount_minor: int
    currency: str
    expense_date: date


class ExpenseDraftRead(BaseModel):
    id: UUID
    group_id: UUID
    status: str
    expires_at: datetime
    created_at: datetime
    confirmed_expense_id: UUID | None
    preview: ExpensePreview
    duplicate_candidates: list[DuplicateCandidate]
    source: dict[str, Any] | None
