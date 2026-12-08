from datetime import datetime

from fastapi import APIRouter, Request

from app.auth.dependencies import CurrentUser, DbSession
from app.core.envelope import Envelope, envelope
from app.schemas.alerts import AlertRead
from app.services import alerts as alert_service

router = APIRouter(tags=["alerts"])


@router.get("/alerts", response_model=Envelope[list[AlertRead]])
def list_alerts(
    request: Request,
    user: CurrentUser,
    session: DbSession,
    since: datetime | None = None,
) -> Envelope[list[AlertRead]]:
    return envelope(
        request,
        alert_service.get_alerts(session, user, since=since),
    )
