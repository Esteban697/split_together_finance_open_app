"""AI-assisted group icons with a deterministic fallback.

The model may choose only a curated emoji. It never receives financial data and
has no authority beyond selecting an icon; failures fall back to rules.
"""

import json
import logging
import time
from typing import Literal
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.domain.group_icons import GROUP_ICON_EMOJIS, rule_group_icon
from app.models import User
from app.schemas.group import GroupIconRead
from app.services.ai_quota import try_consume_ai_call
from app.services.groups import (
    ensure_not_archived,
    lock_group_for_member,
    require_membership,
)
from app.services.ollama import OllamaGroupIconSuggester

logger = logging.getLogger("splittogether.intelligence")


def suggest_group_icon(
    session: Session,
    group_id: UUID,
    user: User,
) -> GroupIconRead:
    """Choose and persist an emoji icon for a group.

    Only admins can change shared group settings. The group row is locked only
    for the write, so a slow model call does not hold the lock.
    """
    started = time.perf_counter()
    group, _ = require_membership(session, group_id, user, admin=True)
    ensure_not_archived(group)

    settings = get_settings()
    icon: str | None = None
    source: Literal["ai", "rules"] = "rules"
    ai_quota_limited = False

    if settings.intelligence_llm_enabled:
        if try_consume_ai_call(session, user, "group_icon"):
            suggestion = OllamaGroupIconSuggester(settings).suggest(
                group.name,
                group.description,
            )
            if (
                suggestion is not None
                and suggestion.emoji in GROUP_ICON_EMOJIS
                and suggestion.confidence >= 0.4
            ):
                icon = suggestion.emoji
                source = "ai"
        else:
            ai_quota_limited = True

    if icon is None:
        icon = rule_group_icon(group.name, group.description)

    group, _ = lock_group_for_member(session, group_id, user, admin=True)
    ensure_not_archived(group)
    group.icon = icon
    session.commit()
    session.refresh(group)

    logger.info(
        json.dumps(
            {
                "event": "intelligence_run",
                "feature": "group_icon",
                "source": source,
                "ai_enabled": settings.intelligence_llm_enabled,
                "ai_fallback": settings.intelligence_llm_enabled and source != "ai",
                "ai_quota_limited": ai_quota_limited,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            },
            separators=(",", ":"),
        )
    )
    return GroupIconRead(icon=icon, source=source)
