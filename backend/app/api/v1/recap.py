from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request

from app.auth.dependencies import CurrentUser, DbSession
from app.core.envelope import Envelope, envelope
from app.schemas.recap import GroupRecapRead
from app.services import recap as recap_service

router = APIRouter(tags=["intelligence"])


@router.get(
    "/groups/{group_id}/recap",
    response_model=Envelope[GroupRecapRead],
)
def get_group_recap(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
    language: Literal["en", "es"] = "en",
) -> Envelope[GroupRecapRead]:
    return envelope(
        request,
        recap_service.get_group_recap(
            session,
            group_id,
            user,
            language=language,
        ),
    )
