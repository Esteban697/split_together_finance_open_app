from uuid import uuid4

from sqlalchemy.orm import Session, sessionmaker

from app.models import RateLimitMinute, User
from app.services.rate_limit import try_consume_minute


def test_minute_limit_allows_then_denies_without_incrementing(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        user = User(id=uuid4(), display_name="Alex")
        session.add(user)
        session.commit()

        assert try_consume_minute(session, user, "ai", 2) is True
        assert try_consume_minute(session, user, "ai", 2) is True
        assert try_consume_minute(session, user, "ai", 2) is False
        assert try_consume_minute(session, user, "ai", 2) is False

        rows = session.query(RateLimitMinute).all()
        assert len(rows) == 1
        assert rows[0].call_count == 2


def test_minute_limit_is_separate_per_feature(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        user = User(id=uuid4(), display_name="Alex")
        session.add(user)
        session.commit()

        assert try_consume_minute(session, user, "ai", 1) is True
        assert try_consume_minute(session, user, "ai", 1) is False
        assert try_consume_minute(session, user, "write", 1) is True
        assert try_consume_minute(session, user, "write", 1) is False
