"""Biomedical NLP extraction ORM model with provenance and human-review status."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class NlpExtraction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Candidate entity or relation extracted by the Biomedical NLP engine."""

    __tablename__ = "nlp_extractions"

    analysis_run_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    publication_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("publications.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    text_span: Mapped[str] = mapped_column(String(512), nullable=False)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False)
    normalized_medicine_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("medicines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    normalized_adverse_event_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("adverse_events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    relation_type: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    subject_span: Mapped[str | None] = mapped_column(String(255), nullable=True)
    object_span: Mapped[str | None] = mapped_column(String(255), nullable=True)
    negated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="candidate",
        index=True,
    )
    reviewed_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
