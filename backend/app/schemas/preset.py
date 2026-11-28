from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.expense import SplitIn


class SplitPresetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    split: SplitIn

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class SplitPresetRead(BaseModel):
    id: UUID
    group_id: UUID
    name: str
    split: SplitIn
    created_by: UUID
    created_at: datetime
    updated_at: datetime
