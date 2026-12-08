"""Per-user daily quota for storage-growing writes.

The quota is stored in PostgreSQL so every Cloud Run instance shares it. It
protects the free-tier database from a single authenticated account creating
unbounded groups, expenses, drafts, invitations, presets or settlements.
"""

from collections.abc import Callable
from typing import Any

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import RateLimitError
from app.db.base import utcnow
from app.models import User, WriteUsageDaily
from app.services.rate_limit import try_consume_minute


def _dialect_insert(session: Session) -> Callable[..., Any] | None:
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        return pg_insert
    if dialect == "sqlite":
        return sqlite_insert
    return None


def _finish(session: Session, commit: bool) -> None:
    if commit:
        session.commit()
    else:
        session.flush()


def try_consume_write(
    session: Session,
    user: User,
    *,
    commit: bool = True,
) -> bool:
    """Consume one unit of the user's daily write quota.

    Returns True when the write is allowed. The counter never exceeds the
    configured limit, so repeated denied requests do not grow the row.
    """
    limit = get_settings().daily_write_limit
    usage_date = utcnow().date()

    insert = _dialect_insert(session)
    if insert is not None:
        statement = (
            insert(WriteUsageDaily)
            .values(user_id=user.id, usage_date=usage_date, write_count=1)
            .on_conflict_do_nothing(
                index_elements=[WriteUsageDaily.user_id, WriteUsageDaily.usage_date]
            )
        )
        inserted = (
            session.execute(statement.returning(WriteUsageDaily.write_count)).first() is not None
        )
        if inserted:
            _finish(session, commit)
            return True

        incremented = (
            session.execute(
                update(WriteUsageDaily)
                .where(
                    WriteUsageDaily.user_id == user.id,
                    WriteUsageDaily.usage_date == usage_date,
                    WriteUsageDaily.write_count < limit,
                )
                .values(write_count=WriteUsageDaily.write_count + 1)
                .returning(WriteUsageDaily.write_count)
            ).first()
            is not None
        )
        _finish(session, commit)
        return incremented

    row = session.get(WriteUsageDaily, (user.id, usage_date))
    if row is None:
        session.add(
            WriteUsageDaily(
                user_id=user.id,
                usage_date=usage_date,
                write_count=1,
            )
        )
        _finish(session, commit)
        return True
    if row.write_count >= limit:
        _finish(session, commit)
        return False
    row.write_count += 1
    _finish(session, commit)
    return True


def consume_write_or_raise(
    session: Session,
    user: User,
    *,
    commit: bool = True,
) -> None:
    settings = get_settings()
    if not try_consume_minute(
        session,
        user,
        "write",
        settings.write_minute_limit,
        commit=commit,
    ):
        raise RateLimitError(
            "Too many writes. Try again in a minute.",
            code="WRITE_RATE_LIMITED",
        )
    if not try_consume_write(session, user, commit=commit):
        raise RateLimitError(
            "Daily write limit reached. Try again tomorrow.",
            code="WRITE_QUOTA_EXCEEDED",
        )
