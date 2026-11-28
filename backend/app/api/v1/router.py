from fastapi import APIRouter

from app.core.config import get_settings

router = APIRouter(tags=["meta"])


@router.get("")
def api_root() -> dict[str, str]:
    """Small machine-readable identity for the current API version."""
    settings = get_settings()
    return {"name": settings.app_name, "version": "0.1.0", "api": "v1"}
