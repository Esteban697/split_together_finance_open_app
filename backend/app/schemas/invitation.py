from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.group import GroupRead, MemberRead


class InvitationCreate(BaseModel):
    expires_in_days: int | None = Field(default=None, ge=1, le=366)


class InvitationAccept(BaseModel):
    token: str = Field(min_length=8, max_length=200)


class InvitationCreated(BaseModel):
    id: UUID
    group_id: UUID
    token: str
    expires_at: datetime
    accept_path: str


class InvitationRevoked(BaseModel):
    id: UUID
    group_id: UUID
    revoked_at: datetime


class InvitationAccepted(BaseModel):
    group: GroupRead
    member: MemberRead
