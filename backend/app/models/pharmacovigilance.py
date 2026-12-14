"""Pharmacovigilance spontaneous reports and statistical safety signal models."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import (
    Boolean,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class SafetyReport(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Validated adverse-event report with explicit version & deduplication flags."""

    __tablename__ = "safety_reports"
    __table_args__ = (
        UniqueConstraint(
            "evidence_source_id",
            "external_report_id",
            "report_version",
            name="uq_safety_report_source_version",
        ),
    )

    evidence_source_id: Mapped[UUID] = mapped_column(
        ForeignKey("evidence_sources.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    pipeline_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("pipeline_runs.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    external_report_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    report_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_latest_version: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        index=True,
    )
    parent_report_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("safety_reports.id", ondelete="SET NULL"),
        nullable=True,
    )
    receive_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    receipt_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    serious: Mapped[bool | None] = mapped_column(Boolean, nullable=True, index=True)
    country: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    reporter_qualification: Mapped[str | None] = mapped_column(String(64), nullable=True)
    raw_payload_ref: Mapped[str] = mapped_column(Text, nullable=False)


class SafetyReportDrug(UUIDPrimaryKeyMixin, Base):
    """Drug entry linked to a safety report, preserving raw string alongside normalized FK."""

    __tablename__ = "safety_report_drugs"

    safety_report_id: Mapped[UUID] = mapped_column(
        ForeignKey("safety_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    medicine_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("medicines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    raw_drug_name: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    drug_characterization: Mapped[str | None] = mapped_column(String(64), nullable=True)
    route: Mapped[str | None] = mapped_column(String(128), nullable=True)
    indication: Mapped[str | None] = mapped_column(String(512), nullable=True)
    mapping_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    mapping_method: Mapped[str | None] = mapped_column(String(64), nullable=True)


class SafetyReportReaction(UUIDPrimaryKeyMixin, Base):
    """Reaction term linked to a safety report, preserving raw reaction text."""

    __tablename__ = "safety_report_reactions"

    safety_report_id: Mapped[UUID] = mapped_column(
        ForeignKey("safety_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    adverse_event_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("adverse_events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    raw_reaction_term: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    outcome_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    mapping_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)


class SafetyReportOutcome(UUIDPrimaryKeyMixin, Base):
    """Standardized serious outcome flags on a report."""

    __tablename__ = "safety_report_outcomes"

    safety_report_id: Mapped[UUID] = mapped_column(
        ForeignKey("safety_reports.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    outcome_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    raw_code: Mapped[str | None] = mapped_column(String(64), nullable=True)


class SafetySignal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Computed PRR/ROR disproportionality signal with full 2x2 contingency counts."""

    __tablename__ = "safety_signals"

    analysis_run_id: Mapped[UUID] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    medicine_id: Mapped[UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    adverse_event_id: Mapped[UUID] = mapped_column(
        ForeignKey("adverse_events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    metric_type: Mapped[str] = mapped_column(String(16), nullable=False)
    a_count: Mapped[int] = mapped_column(Integer, nullable=False)
    b_count: Mapped[int] = mapped_column(Integer, nullable=False)
    c_count: Mapped[int] = mapped_column(Integer, nullable=False)
    d_count: Mapped[int] = mapped_column(Integer, nullable=False)
    estimate: Mapped[float | None] = mapped_column(Float, nullable=True)
    ci_lower_95: Mapped[float | None] = mapped_column(Float, nullable=True)
    ci_upper_95: Mapped[float | None] = mapped_column(Float, nullable=True)
    threshold_met: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    limitations_note: Mapped[str] = mapped_column(Text, nullable=False)
