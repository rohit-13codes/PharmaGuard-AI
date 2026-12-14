"""Health and database readiness inspection service."""

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.schemas.health import ReadinessCheck


def check_database_readiness(settings: Settings) -> ReadinessCheck:
    """Verify database connectivity and pgvector availability without crashing."""
    if not settings.database_url:
        return ReadinessCheck(
            configured=False,
            connected=False,
            pgvector_available=None,
            detail="DATABASE_URL is not configured.",
        )

    is_sqlite = settings.database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {"connect_timeout": 3}
    engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=connect_args)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            if is_sqlite:
                return ReadinessCheck(
                    configured=True,
                    connected=True,
                    pgvector_available=False,
                    detail="SQLite development database connected (pgvector disabled locally).",
                )
            pgvector_row = conn.execute(
                text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
            ).scalar()
            return ReadinessCheck(
                configured=True,
                connected=True,
                pgvector_available=bool(pgvector_row),
                detail="PostgreSQL connection succeeded."
                if pgvector_row
                else "PostgreSQL connected; pgvector extension not yet enabled in database.",
            )
    except SQLAlchemyError as exc:
        return ReadinessCheck(
            configured=True,
            connected=False,
            pgvector_available=None,
            detail=f"Database connection failed: {exc.__class__.__name__}",
        )
    finally:
        engine.dispose()
