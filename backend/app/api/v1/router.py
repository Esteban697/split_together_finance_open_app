from fastapi import APIRouter

from app.api.v1 import (
    agent,
    alerts,
    expense_intelligence,
    expenses,
    groups,
    intelligence,
    invitations,
    invitees,
    me,
    presets,
    recap,
    settlements,
    telegram,
)
from app.core.config import get_settings

router = APIRouter()


@router.get("", tags=["meta"])
def api_root() -> dict[str, str]:
    """Small machine-readable identity for the current API version."""
    settings = get_settings()
    return {"name": settings.app_name, "version": settings.app_version, "api": "v1"}


router.include_router(me.router)
router.include_router(alerts.router)
router.include_router(groups.router)
router.include_router(intelligence.router)
router.include_router(expense_intelligence.router)
router.include_router(recap.router)
router.include_router(expenses.router)
router.include_router(presets.router)
router.include_router(settlements.router)
router.include_router(invitations.router)
router.include_router(invitees.router)
router.include_router(telegram.router)
router.include_router(agent.router)
