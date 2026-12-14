"""SQLAlchemy declarative base and dialect-portable column helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, DateTime, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


JSONType = JSON().with_variant(JSONB(astext_type=Text()), "postgresql")
TSVectorType = Text().with_variant(TSVECTOR(), "postgresql")
Vector384Type = JSON().with_variant(Vector(384), "postgresql")


class Base(DeclarativeBase):
    """Shared declarative base for all PharmaGuard AI ORM models."""


class UUIDPrimaryKeyMixin:
    """Reusable UUID primary key column."""

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)


class TimestampMixin:
    """Reusable timezone-aware created_at timestamp."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
