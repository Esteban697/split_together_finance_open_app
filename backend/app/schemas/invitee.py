from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

InvitationStatus = Literal["pending", "accepted", "declined", "revoked"]


class InviteCandidateRead(BaseModel):
    user_id: UUID
    display_name: str
    avatar_color: str | None
    email_hint: str | None


class InviteeCreate(BaseModel):
    user_id: UUID


class GroupInvitationRead(BaseModel):
    id: UUID
    group_id: UUID
    invited_user_id: UUID
    invited_display_name: str
    avatar_color: str | None
    email_hint: str | None
    status: InvitationStatus
    created_at: datetime


class GroupInvitationStatusRead(BaseModel):
    id: UUID
    status: InvitationStatus
    responded_at: datetime | None


class MyInvitationRead(BaseModel):
    id: UUID
    group_id: UUID
    group_name: str
    group_icon: str | None
    group_currency: str
    invited_by_display_name: str
    created_at: datetime
