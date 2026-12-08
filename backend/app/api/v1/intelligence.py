from uuid import UUID

from fastapi import APIRouter, Request

from app.auth.dependencies import CurrentUser, DbSession
from app.core.envelope import Envelope, envelope
from app.schemas.intelligence import GroupIntelligenceRead
from app.services import intelligence as intelligence_service

router = APIRouter(tags=["intelligence"])


@router.get(
    "/groups/{group_id}/intelligence",
    response_model=Envelope[GroupIntelligenceRead],
)
def get_group_intelligence(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[GroupIntelligenceRead]:
    return envelope(
        request,
        intelligence_service.get_group_intelligence(session, group_id, user),
    )
