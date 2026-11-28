from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

# Small pool: Cloud Run is capped at a few instances and Neon/poolers have
# connection limits. pool_pre_ping replaces connections closed by autosuspend.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=settings.database_pool_size,
    max_overflow=0,
    pool_recycle=settings.database_pool_recycle_seconds,
    pool_timeout=10,
    connect_args={"connect_timeout": settings.database_connect_timeout_seconds},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Generator[Session]:
    """FastAPI dependency yielding a request-scoped database session."""
    with SessionLocal() as session:
        yield session
