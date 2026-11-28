from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.auth.dependencies import CurrentUser, DbSession
from app.core.envelope import Envelope, envelope
from app.schemas.settlement import (
    GroupBalances,
    SettlementCreate,
    SettlementPage,
    SettlementRead,
    SettlementSuggestions,
)
from app.services import balances as balance_service
from app.services import settlements as settlement_service

router = APIRouter(tags=["settlements"])


@router.get("/groups/{group_id}/balances", response_model=Envelope[GroupBalances])
def get_balances(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[GroupBalances]:
    return envelope(request, balance_service.get_balances(session, group_id, user))


@router.get(
    "/groups/{group_id}/settlements/suggestions",
    response_model=Envelope[SettlementSuggestions],
)
def get_suggestions(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[SettlementSuggestions]:
    return envelope(request, balance_service.get_suggestions(session, group_id, user))


@router.get(
    "/groups/{group_id}/settlements",
    response_model=Envelope[SettlementPage],
)
def list_settlements(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    cursor: str | None = None,
) -> Envelope[SettlementPage]:
    page = settlement_service.list_settlements(
        session,
        group_id,
        user,
        limit=limit,
        cursor=cursor,
    )
    return envelope(request, page)


@router.post(
    "/groups/{group_id}/settlements",
    response_model=Envelope[SettlementRead],
    status_code=201,
)
def record_settlement(
    request: Request,
    group_id: UUID,
    data: SettlementCreate,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[SettlementRead]:
    settlement = settlement_service.record_settlement(
        session,
        group_id,
        user,
        data,
    )
    return envelope(request, settlement)
