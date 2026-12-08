import json
from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, model_validator

from app.schemas.expense import ExpenseCreate, ExpensePreview, SplitIn

MAX_DRAFT_METADATA_BYTES = 32_768
MAX_DRAFT_METADATA_DEPTH = 8


def _json_depth(value: object) -> int:
    """Return nesting depth without recursion, so hostile input cannot overflow the stack."""
    max_depth = 0
    stack: list[tuple[object, int]] = [(value, 1)]
    while stack:
        current, depth = stack.pop()
        max_depth = max(max_depth, depth)
        if depth > MAX_DRAFT_METADATA_DEPTH:
            return depth
        if isinstance(current, dict):
            stack.extend((item, depth + 1) for item in current.values())
        elif isinstance(current, list):
            stack.extend((item, depth + 1) for item in current)
    return max_depth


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

    @model_validator(mode="after")
    def validate_metadata_bounds(self) -> "ExpenseDraftCreate":
        for field_name in ("receipt_extraction", "source"):
            value = getattr(self, field_name)
            if value is None:
                continue
            if _json_depth(value) > MAX_DRAFT_METADATA_DEPTH:
                raise ValueError(f"{field_name} is nested too deeply.")
            encoded = json.dumps(value, ensure_ascii=False).encode("utf-8")
            if len(encoded) > MAX_DRAFT_METADATA_BYTES:
                raise ValueError(f"{field_name} is too large.")
        return self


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
