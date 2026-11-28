from uuid import UUID

from fastapi import APIRouter, Request

from app.auth.dependencies import CurrentUser, DbSession
from app.core.envelope import Envelope, envelope
from app.schemas.preset import SplitPresetCreate, SplitPresetRead
from app.services import presets as preset_service

router = APIRouter(tags=["split-presets"])


@router.get(
    "/groups/{group_id}/split-presets",
    response_model=Envelope[list[SplitPresetRead]],
)
def list_presets(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[list[SplitPresetRead]]:
    return envelope(request, preset_service.list_presets(session, group_id, user))


@router.post(
    "/groups/{group_id}/split-presets",
    response_model=Envelope[SplitPresetRead],
    status_code=201,
)
def create_preset(
    request: Request,
    group_id: UUID,
    data: SplitPresetCreate,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[SplitPresetRead]:
    preset = preset_service.create_preset(session, group_id, user, data)
    return envelope(request, preset)


@router.delete(
    "/groups/{group_id}/split-presets/{preset_id}",
    response_model=Envelope[SplitPresetRead],
)
def delete_preset(
    request: Request,
    group_id: UUID,
    preset_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[SplitPresetRead]:
    preset = preset_service.delete_preset(session, group_id, preset_id, user)
    return envelope(request, preset)
