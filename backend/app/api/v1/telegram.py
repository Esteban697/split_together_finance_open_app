from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.auth.agent import get_agent_telegram_id, require_agent_service
from app.auth.dependencies import CurrentUser, DbSession
from app.core.envelope import Envelope, envelope
from app.schemas.telegram import (
    TelegramLinkCompleteRead,
    TelegramLinkCompleteRequest,
    TelegramLinkStart,
    TelegramLinkStatus,
)
from app.services import telegram as telegram_service

router = APIRouter(tags=["telegram"])


@router.post(
    "/integrations/telegram/link/start",
    response_model=Envelope[TelegramLinkStart],
    status_code=201,
)
def start_telegram_link(
    request: Request,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[TelegramLinkStart]:
    token, expires_at = telegram_service.start_link(session, user)
    return envelope(
        request,
        TelegramLinkStart(token=token, expires_at=expires_at),
    )


@router.post(
    "/integrations/telegram/link/complete",
    response_model=Envelope[TelegramLinkCompleteRead],
)
def complete_telegram_link(
    request: Request,
    data: TelegramLinkCompleteRequest,
    service: Annotated[None, Depends(require_agent_service)],
    telegram_id: Annotated[int, Depends(get_agent_telegram_id)],
    session: DbSession,
) -> Envelope[TelegramLinkCompleteRead]:
    link, user = telegram_service.complete_link(session, telegram_id, data.token)
    return envelope(
        request,
        TelegramLinkCompleteRead(
            user_id=user.id,
            display_name=user.display_name,
            telegram_id=link.telegram_id,
            linked_at=link.linked_at,
        ),
    )


@router.get(
    "/integrations/telegram/link/status",
    response_model=Envelope[TelegramLinkStatus],
)
def telegram_link_status(
    request: Request,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[TelegramLinkStatus]:
    return envelope(request, telegram_service.get_link_status(session, user))


@router.delete(
    "/integrations/telegram/link",
    response_model=Envelope[TelegramLinkStatus],
)
def unlink_telegram(
    request: Request,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[TelegramLinkStatus]:
    return envelope(request, telegram_service.unlink(session, user))
