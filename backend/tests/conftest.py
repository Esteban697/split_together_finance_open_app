import os
from collections.abc import Callable, Iterator
from uuid import uuid4

from tests.support import (
    TEST_AGENT_TOKEN,
    TEST_AUDIENCE,
    TEST_ISSUER,
    TEST_SECRET,
    ApiUser,
    mint_token,
)

os.environ["APP_ENV"] = "test"
os.environ["AUTH_ISSUER"] = TEST_ISSUER
os.environ["AUTH_AUDIENCE"] = TEST_AUDIENCE
os.environ["AUTH_JWT_SECRET"] = TEST_SECRET
os.environ["AGENT_SERVICE_TOKEN"] = TEST_AGENT_TOKEN
# Keep the suite deterministic and offline even when the local .env enables Ollama.
os.environ["INTELLIGENCE_LLM_ENABLED"] = "false"
# API tests perform many fast writes against in-memory SQLite; keep the shared
# minute windows out of the way unless a test overrides the settings.
os.environ["AI_MINUTE_CALL_LIMIT"] = "1000"
os.environ["WRITE_MINUTE_LIMIT"] = "1000"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.dependencies import get_token_verifier
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_session
from app.main import app


@pytest.fixture
def session_factory() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory: sessionmaker[Session] = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    yield factory
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    get_settings.cache_clear()
    get_token_verifier.cache_clear()

    def override_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def mint() -> Callable[..., str]:
    return mint_token


@pytest.fixture
def make_user() -> Callable[..., ApiUser]:
    def _make_user(name: str = "Alex", email: str | None = None) -> ApiUser:
        user_id = uuid4()
        token = mint_token(
            str(user_id),
            email=email or f"{name.lower()}@example.com",
            name=name,
        )
        return ApiUser(id=user_id, headers={"Authorization": f"Bearer {token}"})

    return _make_user
