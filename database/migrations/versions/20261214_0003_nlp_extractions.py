"""Add nlp_extractions table for Biomedical NLP candidates and human review.

Revision ID: 20261214_0003
Revises: 20261214_0002
Create Date: 2026-12-14
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20261214_0003"
down_revision = "20261214_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create nlp_extractions table and indexes."""
    op.create_table(
        "nlp_extractions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("analysis_run_id", sa.Uuid(), nullable=True),
        sa.Column("publication_id", sa.Uuid(), nullable=True),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("text_span", sa.String(length=512), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("normalized_medicine_id", sa.Uuid(), nullable=True),
        sa.Column("normalized_adverse_event_id", sa.Uuid(), nullable=True),
        sa.Column("relation_type", sa.String(length=64), nullable=True),
        sa.Column("subject_span", sa.String(length=255), nullable=True),
        sa.Column("object_span", sa.String(length=255), nullable=True),
        sa.Column("negated", sa.Boolean(), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["analysis_run_id"], ["analysis_runs.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["publication_id"], ["publications.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["normalized_medicine_id"], ["medicines.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["normalized_adverse_event_id"], ["adverse_events.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    for col in (
        "analysis_run_id",
        "publication_id",
        "entity_type",
        "normalized_medicine_id",
        "normalized_adverse_event_id",
        "relation_type",
        "review_status",
    ):
        op.create_index(f"ix_nlp_extractions_{col}", "nlp_extractions", [col])


def downgrade() -> None:
    """Drop nlp_extractions table."""
    op.drop_table("nlp_extractions")
