from uuid import uuid4

from pydantic import SecretStr
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import utcnow
from app.models import AIUsageDaily, User
from app.services.ai_quota import try_consume_ai_call


def test_quota_allows_limit_then_denies_without_incrementing(
    session_factory: sessionmaker[Session],
    monkeypatch,
) -> None:
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        ai_daily_call_limit=2,
        _env_file=None,
    )
    monkeypatch.setattr("app.services.ai_quota.get_settings", lambda: settings)

    with session_factory() as session:
        user = User(id=uuid4(), display_name="Alex")
        session.add(user)
        session.commit()

        assert try_consume_ai_call(session, user, "expense_suggestion") is True
        assert try_consume_ai_call(session, user, "expense_suggestion") is True
        assert try_consume_ai_call(session, user, "expense_suggestion") is False
        assert try_consume_ai_call(session, user, "expense_suggestion") is False

        row = session.get(
            AIUsageDaily,
            (user.id, "expense_suggestion", utcnow().date()),
        )
        assert row is not None
        assert row.call_count == 2


def test_ai_minute_burst_limit_blocks_before_daily_quota(
    session_factory: sessionmaker[Session],
    monkeypatch,
) -> None:
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        ai_daily_call_limit=10,
        ai_minute_call_limit=1,
        _env_file=None,
    )
    monkeypatch.setattr("app.services.ai_quota.get_settings", lambda: settings)

    with session_factory() as session:
        user = User(id=uuid4(), display_name="Alex")
        session.add(user)
        session.commit()

        assert try_consume_ai_call(session, user, "expense_suggestion") is True
        assert try_consume_ai_call(session, user, "expense_suggestion") is False

        row = session.get(
            AIUsageDaily,
            (user.id, "expense_suggestion", utcnow().date()),
        )
        assert row is not None
        assert row.call_count == 1


def test_quota_is_separate_per_feature(
    session_factory: sessionmaker[Session],
    monkeypatch,
) -> None:
    settings = Settings(
        app_env="test",
        auth_mode="dev",
        auth_jwt_secret=SecretStr("test-secret"),
        ai_daily_call_limit=1,
        _env_file=None,
    )
    monkeypatch.setattr("app.services.ai_quota.get_settings", lambda: settings)

    with session_factory() as session:
        user = User(id=uuid4(), display_name="Alex")
        session.add(user)
        session.commit()

        assert try_consume_ai_call(session, user, "expense_suggestion") is True
        assert try_consume_ai_call(session, user, "expense_suggestion") is False
        assert try_consume_ai_call(session, user, "group_recap") is True
        assert try_consume_ai_call(session, user, "group_recap") is False
