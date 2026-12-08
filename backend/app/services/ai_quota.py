"""Per-user daily quota for paid AI calls.

The quota is stored in PostgreSQL so it is shared by every Cloud Run instance.
An insert-or-atomic-increment keeps the counter at the configured ceiling even
under concurrent requests. The quota only gates optional model calls; the
deterministic category, duplicate, preset, alert and recap facts always work.
"""

from collections.abc import Callable
from typing import Any

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utcnow
from app.models import AIUsageDaily, User
from app.services.rate_limit import try_consume_minute


def _dialect_insert(session: Session) -> Callable[..., Any] | None:
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        return pg_insert
    if dialect == "sqlite":
        return sqlite_insert
    return None


def try_consume_ai_call(session: Session, user: User, feature: str) -> bool:
    """Consume one unit of the user's daily quota for a feature.

    Returns True when the call is allowed. The counter never exceeds the
    configured limit, so repeated denied requests do not grow the row.
    """
    settings = get_settings()
    if not try_consume_minute(session, user, "ai", settings.ai_minute_call_limit):
        return False
    limit = settings.ai_daily_call_limit
    usage_date = utcnow().date()
    key = (user.id, feature, usage_date)

    insert = _dialect_insert(session)
    if insert is not None:
        statement = (
            insert(AIUsageDaily)
            .values(
                user_id=user.id,
                feature=feature,
                usage_date=usage_date,
                call_count=1,
            )
            .on_conflict_do_nothing(
                index_elements=[
                    AIUsageDaily.user_id,
                    AIUsageDaily.feature,
                    AIUsageDaily.usage_date,
                ]
            )
        )
        inserted = session.execute(statement.returning(AIUsageDaily.call_count)).first() is not None
        if inserted:
            session.commit()
            return True

        incremented = (
            session.execute(
                update(AIUsageDaily)
                .where(
                    AIUsageDaily.user_id == user.id,
                    AIUsageDaily.feature == feature,
                    AIUsageDaily.usage_date == usage_date,
                    AIUsageDaily.call_count < limit,
                )
                .values(call_count=AIUsageDaily.call_count + 1)
                .returning(AIUsageDaily.call_count)
            ).first()
            is not None
        )
        session.commit()
        return incremented

    # Portable fallback for an unexpected dialect. SQLite and PostgreSQL use
    # the atomic path above.
    row = session.get(AIUsageDaily, key)
    if row is None:
        session.add(
            AIUsageDaily(
                user_id=user.id,
                feature=feature,
                usage_date=usage_date,
                call_count=1,
            )
        )
        session.commit()
        return True
    if row.call_count >= limit:
        session.commit()
        return False
    row.call_count += 1
    session.commit()
    return True
