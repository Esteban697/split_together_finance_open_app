import secrets
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ForbiddenError, ServiceUnavailableError, UnauthorizedError
from app.db.session import get_session
from app.models import User
from app.services.telegram import resolve_telegram_user

_agent_bearer = HTTPBearer(
    auto_error=False,
    scheme_name="AgentServiceToken",
    description="Service-to-service token for the Telegram agent integration.",
)


@dataclass(frozen=True)
class AgentIdentity:
    user: User
    telegram_id: int


def require_agent_service(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(_agent_bearer),
    ],
) -> None:
    settings = get_settings()
    configured = settings.agent_service_token
    if configured is None:
        raise ServiceUnavailableError(
            "The agent integration is not configured.",
            code="AGENT_NOT_CONFIGURED",
        )
    if credentials is None or not secrets.compare_digest(
        credentials.credentials,
        configured.get_secret_value(),
    ):
        raise UnauthorizedError(
            "Invalid integration credentials.",
            code="INVALID_AGENT_TOKEN",
        )


def get_agent_telegram_id(
    telegram_user_id: Annotated[str, Header(alias="X-Telegram-User-Id")],
) -> int:
    try:
        value = int(telegram_user_id.strip())
    except ValueError as exc:
        raise UnauthorizedError(
            "Invalid Telegram user id.",
            code="INVALID_TELEGRAM_ID",
        ) from exc
    if value <= 0:
        raise UnauthorizedError(
            "Invalid Telegram user id.",
            code="INVALID_TELEGRAM_ID",
        )
    return value


def get_agent_identity(
    service: Annotated[None, Depends(require_agent_service)],
    telegram_id: Annotated[int, Depends(get_agent_telegram_id)],
    session: Annotated[Session, Depends(get_session)],
) -> AgentIdentity:
    user = resolve_telegram_user(session, telegram_id)
    if user is None:
        raise ForbiddenError(
            "This Telegram account is not linked to a SplitTogether account.",
            code="TELEGRAM_NOT_LINKED",
        )
    return AgentIdentity(user=user, telegram_id=telegram_id)
