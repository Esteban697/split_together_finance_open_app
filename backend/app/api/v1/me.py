from fastapi import APIRouter, Request

from app.auth.dependencies import CurrentUser, DbSession
from app.core.envelope import Envelope, envelope
from app.schemas.me import MeRead, MeUpdate
from app.services.users import update_me

router = APIRouter(tags=["me"])


@router.get("/me", response_model=Envelope[MeRead])
def read_me(request: Request, user: CurrentUser) -> Envelope[MeRead]:
    return envelope(request, MeRead.model_validate(user))


@router.patch("/me", response_model=Envelope[MeRead])
def patch_me(
    request: Request,
    data: MeUpdate,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[MeRead]:
    updated = update_me(session, user, data)
    return envelope(request, MeRead.model_validate(updated))
