from fastapi import APIRouter, Request

from app.auth.dependencies import CurrentUser, DbSession
from app.core.envelope import Envelope, envelope
from app.schemas.invitation import InvitationAccept, InvitationAccepted
from app.services.invitations import accept_invitation

router = APIRouter(tags=["invitations"])


@router.post(
    "/invitations/accept",
    response_model=Envelope[InvitationAccepted],
)
def accept(
    request: Request,
    data: InvitationAccept,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[InvitationAccepted]:
    return envelope(request, accept_invitation(session, user, data.token))
