"""Shared per-user, per-feature minute-window burst limiter."""

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import delete, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models import RateLimitMinute, User

WINDOW_MINUTES = 1
CLEANUP_INTERVAL = timedelta(hours=1)
RETENTION_MINUTES = 24 * 60

_last_cleanup: dict[tuple[UUID, str], datetime] = {}


def _dialect_insert(session: Session) -> Callable[..., Any] | None:
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        return pg_insert
    if dialect == "sqlite":
        return sqlite_insert
    return None


def _maybe_cleanup(
    session: Session,
    user_id: UUID,
    feature: str,
    current_minute: int,
) -> None:
    now = utcnow()
    key = (user_id, feature)
    last = _last_cleanup.get(key)
    if last is not None and now - last < CLEANUP_INTERVAL:
        return
    _last_cleanup[key] = now
    session.execute(
        delete(RateLimitMinute).where(
            RateLimitMinute.user_id == user_id,
            RateLimitMinute.feature == feature,
            RateLimitMinute.window_minute < current_minute - RETENTION_MINUTES,
        )
    )


def _finish(session: Session, commit: bool) -> None:
    if commit:
        session.commit()
    else:
        session.flush()


def try_consume_minute(
    session: Session,
    user: User,
    feature: str,
    limit: int,
    *,
    commit: bool = True,
) -> bool:
    """Consume one unit of a per-minute window. False means the limit is hit."""
    current_minute = int(utcnow().timestamp()) // (60 * WINDOW_MINUTES)
    _maybe_cleanup(session, user.id, feature, current_minute)

    insert = _dialect_insert(session)
    if insert is not None:
        statement = (
            insert(RateLimitMinute)
            .values(
                user_id=user.id,
                feature=feature,
                window_minute=current_minute,
                call_count=1,
            )
            .on_conflict_do_nothing(
                index_elements=[
                    RateLimitMinute.user_id,
                    RateLimitMinute.feature,
                    RateLimitMinute.window_minute,
                ]
            )
        )
        inserted = (
            session.execute(statement.returning(RateLimitMinute.call_count)).first() is not None
        )
        if inserted:
            _finish(session, commit)
            return True

        incremented = (
            session.execute(
                update(RateLimitMinute)
                .where(
                    RateLimitMinute.user_id == user.id,
                    RateLimitMinute.feature == feature,
                    RateLimitMinute.window_minute == current_minute,
                    RateLimitMinute.call_count < limit,
                )
                .values(call_count=RateLimitMinute.call_count + 1)
                .returning(RateLimitMinute.call_count)
            ).first()
            is not None
        )
        _finish(session, commit)
        return incremented

    row = session.get(
        RateLimitMinute,
        (user.id, feature, current_minute),
    )
    if row is None:
        session.add(
            RateLimitMinute(
                user_id=user.id,
                feature=feature,
                window_minute=current_minute,
                call_count=1,
            )
        )
        _finish(session, commit)
        return True
    if row.call_count >= limit:
        _finish(session, commit)
        return False
    row.call_count += 1
    _finish(session, commit)
    return True
