from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.domain.expenses import DEFAULT_EXPENSE_CATEGORY, EXPENSE_CATEGORIES

MAX_SPLIT_PARTICIPANTS = 200
MAX_SPLIT_ITEMS = 100


def _clean_text(value: object, *, empty_to_none: bool) -> object:
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    if empty_to_none and not stripped:
        return None
    return stripped


class PayerAllocationIn(BaseModel):
    user_id: UUID
    amount_minor: int = Field(gt=0, le=10**15)


class EqualSplitIn(BaseModel):
    method: Literal["equal"]
    participant_user_ids: list[UUID] = Field(
        min_length=1,
        max_length=MAX_SPLIT_PARTICIPANTS,
    )


class ExactAllocationIn(BaseModel):
    user_id: UUID
    amount_minor: int = Field(ge=0, le=10**15)


class ExactSplitIn(BaseModel):
    method: Literal["exact"]
    allocations: list[ExactAllocationIn] = Field(
        min_length=1,
        max_length=MAX_SPLIT_PARTICIPANTS,
    )


class PercentageAllocationIn(BaseModel):
    user_id: UUID
    basis_points: int = Field(ge=0, le=10_000)


class PercentageSplitIn(BaseModel):
    method: Literal["percentage"]
    allocations: list[PercentageAllocationIn] = Field(
        min_length=1,
        max_length=MAX_SPLIT_PARTICIPANTS,
    )


class WeightedAllocationIn(BaseModel):
    user_id: UUID
    weight: int = Field(gt=0, le=1_000_000)


class WeightedSplitIn(BaseModel):
    method: Literal["weighted"]
    allocations: list[WeightedAllocationIn] = Field(
        min_length=1,
        max_length=MAX_SPLIT_PARTICIPANTS,
    )


class ItemIn(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    amount_minor: int = Field(gt=0, le=10**15)
    participant_user_ids: list[UUID] = Field(
        min_length=1,
        max_length=MAX_SPLIT_PARTICIPANTS,
    )

    @field_validator("description", mode="before")
    @classmethod
    def strip_description(cls, value: object) -> object:
        return _clean_text(value, empty_to_none=False)


class ItemizedSplitIn(BaseModel):
    method: Literal["itemized"]
    items: list[ItemIn] = Field(min_length=1, max_length=MAX_SPLIT_ITEMS)


SplitIn = Annotated[
    EqualSplitIn | ExactSplitIn | PercentageSplitIn | WeightedSplitIn | ItemizedSplitIn,
    Field(discriminator="method"),
]


class ExpenseCreate(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    amount_minor: int = Field(gt=0, le=10**15)
    currency: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    category: str = DEFAULT_EXPENSE_CATEGORY
    expense_date: date | None = None
    payer_allocations: list[PayerAllocationIn] = Field(
        min_length=1,
        max_length=MAX_SPLIT_PARTICIPANTS,
    )
    split: SplitIn
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("description", mode="before")
    @classmethod
    def strip_description(cls, value: object) -> object:
        return _clean_text(value, empty_to_none=False)

    @field_validator("notes", mode="before")
    @classmethod
    def clean_notes(cls, value: object) -> object:
        return _clean_text(value, empty_to_none=True)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        return value.upper() if value is not None else None

    @field_validator("category")
    @classmethod
    def normalize_category(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in EXPENSE_CATEGORIES:
            raise ValueError(
                "Unknown category; expected one of: " + ", ".join(sorted(EXPENSE_CATEGORIES)) + "."
            )
        return normalized


class ExpenseUpdate(BaseModel):
    description: str | None = Field(default=None, min_length=1, max_length=200)
    amount_minor: int | None = Field(default=None, gt=0, le=10**15)
    currency: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    category: str | None = None
    expense_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    payer_allocations: list[PayerAllocationIn] | None = Field(
        default=None,
        max_length=MAX_SPLIT_PARTICIPANTS,
    )
    split: SplitIn | None = None

    @field_validator("description", mode="before")
    @classmethod
    def strip_description(cls, value: object) -> object:
        return _clean_text(value, empty_to_none=False)

    @field_validator("notes", mode="before")
    @classmethod
    def clean_notes(cls, value: object) -> object:
        return _clean_text(value, empty_to_none=True)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        return value.upper() if value is not None else None

    @field_validator("category")
    @classmethod
    def normalize_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().lower()
        if normalized not in EXPENSE_CATEGORIES:
            raise ValueError(
                "Unknown category; expected one of: " + ", ".join(sorted(EXPENSE_CATEGORIES)) + "."
            )
        return normalized


class AllocationRead(BaseModel):
    user_id: UUID
    amount_minor: int


class ExpenseRead(BaseModel):
    id: UUID
    group_id: UUID
    description: str
    amount_minor: int
    currency: str
    category: str
    expense_date: date
    notes: str | None
    split_method: str
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    payer_allocations: list[AllocationRead]
    allocations: list[AllocationRead]


class ExpensePage(BaseModel):
    items: list[ExpenseRead]
    next_cursor: str | None


class PreviewExpense(BaseModel):
    description: str
    amount_minor: int
    currency: str
    category: str
    expense_date: date


class PreviewValidation(BaseModel):
    total_shares_minor: int
    remaining_minor: int


class ExpensePreview(BaseModel):
    valid: bool = True
    expense: PreviewExpense
    payer_allocations: list[AllocationRead]
    allocations: list[AllocationRead]
    validation: PreviewValidation
    warnings: list[str] = Field(default_factory=list)
