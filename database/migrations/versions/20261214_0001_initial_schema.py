"""Initial PharmaGuard AI relational + vector schema.

Revision ID: 20261214_0001
Revises:
Create Date: 2026-12-14
"""

from __future__ import annotations

from alembic import op
from sqlalchemy import text

from app.models import Base

revision = "20261214_0001"
down_revision = None
branch_labels = None
depends_on = None

_LATER_MIGRATION_TABLES = {"revoked_tokens", "nlp_extractions"}


def upgrade() -> None:
    """Create Phase 3 baseline tables and enable pgvector when running on PostgreSQL."""
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        has_vector = bind.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector')"
            )
        ).scalar()
        if has_vector:
            bind.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    phase3_tables = [
        t
        for name, t in Base.metadata.tables.items()
        if name not in _LATER_MIGRATION_TABLES
    ]
    Base.metadata.create_all(bind=bind, tables=phase3_tables)


def downgrade() -> None:
    """Drop Phase 3 baseline tables."""
    bind = op.get_bind()
    phase3_tables = [
        t
        for name, t in Base.metadata.tables.items()
        if name not in _LATER_MIGRATION_TABLES
    ]
    Base.metadata.drop_all(bind=bind, tables=phase3_tables)
