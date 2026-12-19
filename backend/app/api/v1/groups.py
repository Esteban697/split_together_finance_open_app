from uuid import UUID

from fastapi import APIRouter, Request

from app.auth.dependencies import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.envelope import Envelope, envelope
from app.schemas.group import (
    GroupCreate,
    GroupIconRead,
    GroupRead,
    GroupUpdate,
    MemberRead,
)
from app.schemas.invitation import InvitationCreate, InvitationCreated, InvitationRevoked
from app.services import group_icons as group_icon_service
from app.services import groups as group_service
from app.services import invitations as invitation_service

router = APIRouter(tags=["groups"])


@router.get("/groups", response_model=Envelope[list[GroupRead]])
def list_my_groups(
    request: Request,
    user: CurrentUser,
    session: DbSession,
    include_archived: bool = False,
) -> Envelope[list[GroupRead]]:
    groups = group_service.list_groups(session, user, include_archived=include_archived)
    return envelope(request, groups)


@router.post("/groups", response_model=Envelope[GroupRead], status_code=201)
def create_group(
    request: Request,
    data: GroupCreate,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[GroupRead]:
    return envelope(request, group_service.create_group(session, user, data))


@router.get("/groups/{group_id}", response_model=Envelope[GroupRead])
def get_group(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[GroupRead]:
    return envelope(request, group_service.get_group_detail(session, group_id, user))


@router.patch("/groups/{group_id}", response_model=Envelope[GroupRead])
def update_group(
    request: Request,
    group_id: UUID,
    data: GroupUpdate,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[GroupRead]:
    return envelope(request, group_service.update_group(session, group_id, user, data))


@router.post(
    "/groups/{group_id}/icon/suggest",
    response_model=Envelope[GroupIconRead],
)
def suggest_group_icon(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[GroupIconRead]:
    return envelope(
        request,
        group_icon_service.suggest_group_icon(session, group_id, user),
    )


@router.post("/groups/{group_id}/archive", response_model=Envelope[GroupRead])
def archive_group(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[GroupRead]:
    return envelope(request, group_service.archive_group(session, group_id, user))


@router.get("/groups/{group_id}/members", response_model=Envelope[list[MemberRead]])
def list_members(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[list[MemberRead]]:
    return envelope(request, group_service.list_members(session, group_id, user))


@router.delete(
    "/groups/{group_id}/members/{user_id}",
    response_model=Envelope[MemberRead],
)
def remove_member(
    request: Request,
    group_id: UUID,
    user_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[MemberRead]:
    removed = group_service.remove_member(session, group_id, user, user_id)
    return envelope(request, removed)


@router.post(
    "/groups/{group_id}/invitations",
    response_model=Envelope[InvitationCreated],
    status_code=201,
)
def create_invitation(
    request: Request,
    group_id: UUID,
    data: InvitationCreate,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[InvitationCreated]:
    invitation, token = invitation_service.create_invitation(session, group_id, user, data)
    settings = get_settings()
    return envelope(
        request,
        InvitationCreated(
            id=invitation.id,
            group_id=invitation.group_id,
            token=token,
            expires_at=invitation.expires_at,
            accept_path=f"{settings.api_v1_prefix}/invitations/accept",
        ),
    )


@router.delete(
    "/groups/{group_id}/invitations/{invitation_id}",
    response_model=Envelope[InvitationRevoked],
)
def revoke_invitation(
    request: Request,
    group_id: UUID,
    invitation_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[InvitationRevoked]:
    invitation = invitation_service.revoke_invitation(session, group_id, invitation_id, user)
    assert invitation.revoked_at is not None  # guaranteed by the service
    return envelope(
        request,
        InvitationRevoked(
            id=invitation.id,
            group_id=invitation.group_id,
            revoked_at=invitation.revoked_at,
        ),
    )
