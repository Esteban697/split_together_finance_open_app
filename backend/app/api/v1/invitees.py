from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.auth.dependencies import CurrentUser, DbSession
from app.core.envelope import Envelope, envelope
from app.schemas.invitation import InvitationAccepted
from app.schemas.invitee import (
    GroupInvitationRead,
    GroupInvitationStatusRead,
    InviteCandidateRead,
    InviteeCreate,
    MyInvitationRead,
)
from app.services import invitees as invitee_service

router = APIRouter(tags=["invitations"])


@router.get(
    "/me/invitations",
    response_model=Envelope[list[MyInvitationRead]],
)
def list_my_invitations(
    request: Request,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[list[MyInvitationRead]]:
    return envelope(request, invitee_service.list_my_invitations(session, user))


@router.post(
    "/me/invitations/{invitation_id}/accept",
    response_model=Envelope[InvitationAccepted],
)
def accept_my_invitation(
    request: Request,
    invitation_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[InvitationAccepted]:
    return envelope(
        request,
        invitee_service.accept_my_invitation(session, user, invitation_id),
    )


@router.post(
    "/me/invitations/{invitation_id}/decline",
    response_model=Envelope[GroupInvitationStatusRead],
)
def decline_my_invitation(
    request: Request,
    invitation_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[GroupInvitationStatusRead]:
    return envelope(
        request,
        invitee_service.decline_my_invitation(session, user, invitation_id),
    )


@router.get(
    "/groups/{group_id}/invite-candidates",
    response_model=Envelope[list[InviteCandidateRead]],
)
def search_invite_candidates(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
    q: Annotated[str, Query(min_length=2, max_length=100)] = "",
) -> Envelope[list[InviteCandidateRead]]:
    return envelope(
        request,
        invitee_service.search_candidates(session, group_id, user, q),
    )


@router.get(
    "/groups/{group_id}/invitees",
    response_model=Envelope[list[GroupInvitationRead]],
)
def list_pending_invitees(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[list[GroupInvitationRead]]:
    return envelope(
        request,
        invitee_service.list_pending_invitees(session, group_id, user),
    )


@router.post(
    "/groups/{group_id}/invitees",
    response_model=Envelope[GroupInvitationRead],
    status_code=201,
)
def create_invitee(
    request: Request,
    group_id: UUID,
    data: InviteeCreate,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[GroupInvitationRead]:
    return envelope(
        request,
        invitee_service.create_invitee(session, group_id, user, data),
    )


@router.delete(
    "/groups/{group_id}/invitees/{invitation_id}",
    response_model=Envelope[GroupInvitationStatusRead],
)
def revoke_invitee(
    request: Request,
    group_id: UUID,
    invitation_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[GroupInvitationStatusRead]:
    return envelope(
        request,
        invitee_service.revoke_invitee(session, group_id, invitation_id, user),
    )
