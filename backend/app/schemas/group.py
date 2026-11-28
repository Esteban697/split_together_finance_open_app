from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


def _clean_text(value: object, *, empty_to_none: bool) -> object:
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    if empty_to_none and not stripped:
        return None
    return stripped


class GroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    currency: str = Field(default="EUR", pattern=r"^[A-Za-z]{3}$")
    icon: str | None = Field(default=None, max_length=32)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return _clean_text(value, empty_to_none=False)

    @field_validator("description", "icon", mode="before")
    @classmethod
    def clean_optional_text(cls, value: object) -> object:
        return _clean_text(value, empty_to_none=True)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()


class GroupUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    currency: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    icon: str | None = Field(default=None, max_length=32)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return _clean_text(value, empty_to_none=False)

    @field_validator("description", "icon", mode="before")
    @classmethod
    def clean_optional_text(cls, value: object) -> object:
        return _clean_text(value, empty_to_none=True)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        return value.upper() if value is not None else None


class GroupRead(BaseModel):
    id: UUID
    name: str
    description: str | None
    currency: str
    icon: str | None
    created_by: UUID
    created_at: datetime
    archived_at: datetime | None
    my_role: str
    member_count: int


class MemberRead(BaseModel):
    user_id: UUID
    display_name: str
    role: str
    status: str
    joined_at: datetime

    @classmethod
    def from_member(
        cls,
        *,
        user_id: UUID,
        display_name: str,
        role: str,
        status: str,
        joined_at: datetime,
    ) -> "MemberRead":
        return cls(
            user_id=user_id,
            display_name=display_name,
            role=role,
            status=status,
            joined_at=joined_at,
        )
