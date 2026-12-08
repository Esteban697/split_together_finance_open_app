from uuid import uuid4

from pydantic import SecretStr
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import utcnow
from app.models import User, WriteUsageDaily
from app.services.write_quota import try_consume_write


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
