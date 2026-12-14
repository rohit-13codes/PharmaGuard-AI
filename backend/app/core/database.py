"""SQLAlchemy engine and request-scoped session management."""

from __future__ import annotations

from collections.abc import Generator
from functools import lru_cache

from fastapi import HTTPException, status
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings


@lru_cache(maxsize=8)
def create_cached_engine(database_url: str) -> Engine:
    """Create and cache a SQLAlchemy engine keyed by database_url."""
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    return create_engine(database_url, pool_pre_ping=True, connect_args=connect_args)


def get_session_factory(settings: Settings) -> sessionmaker[Session]:
    """Build a sessionmaker for the configured DATABASE_URL."""
    if not settings.database_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DATABASE_URL is not configured.",
        )
    engine = create_cached_engine(settings.database_url)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db_session() -> Generator[Session]:
    """FastAPI dependency yielding a transactional SQLAlchemy Session."""
    settings = get_settings()
    factory = get_session_factory(settings)
    session = factory()
    try:
        yield session
    finally:
        session.close()
