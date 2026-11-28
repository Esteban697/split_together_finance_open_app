from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class TelegramLinkStart(BaseModel):
    token: str
    expires_at: datetime


class TelegramLinkCompleteRequest(BaseModel):
    token: str = Field(min_length=8, max_length=200)


class TelegramLinkCompleteRead(BaseModel):
    user_id: UUID
    display_name: str
    telegram_id: int
    linked_at: datetime


class TelegramLinkStatus(BaseModel):
    linked: bool
    telegram_id: int | None
    linked_at: datetime | None
