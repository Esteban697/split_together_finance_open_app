from uuid import uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import RateLimitError
from app.db.base import utcnow
from app.models import User, WriteUsageDaily
from app.services.write_quota import consume_write_or_raise, try_consume_write


def test_write_quota_allows_limit_then_denies_without_incrementing(
    session_factory: sessionmaker[Session],
    monkeypatch,
) -> None:
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        daily_write_limit=2,
        _env_file=None,
    )
    monkeypatch.setattr("app.services.write_quota.get_settings", lambda: settings)

    with session_factory() as session:
        user = User(id=uuid4(), display_name="Alex")
        session.add(user)
        session.commit()

        assert try_consume_write(session, user) is True
        assert try_consume_write(session, user) is True
        assert try_consume_write(session, user) is False
        assert try_consume_write(session, user) is False

        row = session.get(WriteUsageDaily, (user.id, utcnow().date()))
        assert row is not None
        assert row.write_count == 2


def test_write_quota_can_join_an_outer_transaction(
    session_factory: sessionmaker[Session],
    monkeypatch,
) -> None:
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        daily_write_limit=10,
        write_minute_limit=10,
        _env_file=None,
    )
    monkeypatch.setattr("app.services.write_quota.get_settings", lambda: settings)

    with session_factory() as session:
        user = User(id=uuid4(), display_name="Alex")
        user_id = user.id
        session.add(user)
        session.commit()

        consume_write_or_raise(session, user, commit=False)
        assert session.in_transaction()
        session.rollback()

    with session_factory() as session:
        assert session.get(WriteUsageDaily, (user_id, utcnow().date())) is None


def test_write_minute_burst_limit_raises_before_daily_quota(
    session_factory: sessionmaker[Session],
    monkeypatch,
) -> None:
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        daily_write_limit=10,
        write_minute_limit=1,
        _env_file=None,
    )
    monkeypatch.setattr("app.services.write_quota.get_settings", lambda: settings)

    with session_factory() as session:
        user = User(id=uuid4(), display_name="Alex")
        session.add(user)
        session.commit()

        consume_write_or_raise(session, user)
        with pytest.raises(RateLimitError) as error:
            consume_write_or_raise(session, user)

        assert error.value.code == "WRITE_RATE_LIMITED"
        row = session.get(WriteUsageDaily, (user.id, utcnow().date()))
        assert row is not None
        assert row.write_count == 1
