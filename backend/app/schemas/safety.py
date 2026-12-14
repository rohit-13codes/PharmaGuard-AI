"""Pharmacovigilance report, descriptive summary, signal, and export schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ProvenanceMeta


class ReportDrugOut(BaseModel):
    """Drug entry attached to an adverse-event report."""

    medicine_id: UUID | None
    raw_drug_name: str
    drug_characterization: str | None
    route: str | None
    indication: str | None
    mapping_confidence: float | None
    mapping_method: str | None


class ReportReactionOut(BaseModel):
    """Reaction entry attached to an adverse-event report."""

    adverse_event_id: UUID | None
    raw_reaction_term: str
    outcome_code: str | None


class ReportOutcomeOut(BaseModel):
    """Standardized serious outcome entry."""

    outcome_type: str
    raw_code: str | None


class SafetyReportListItem(BaseModel):
    """Compact adverse-event report item for search listings."""

    id: UUID
    external_report_id: str
    report_version: int
    is_latest_version: bool
    receive_date: date | None
    serious: bool | None
    country: str | None
    drug_names: list[str]
    reaction_terms: list[str]
    raw_payload_ref: str


class SafetyReportDetailOut(BaseModel):
    """Full adverse-event report details with version history and provenance."""

    id: UUID
    external_report_id: str
    report_version: int
    is_latest_version: bool
    parent_report_id: UUID | None
    receive_date: date | None
    receipt_date: date | None
    serious: bool | None
    country: str | None
    reporter_qualification: str | None
    raw_payload_ref: str
    drugs: list[ReportDrugOut]
    reactions: list[ReportReactionOut]
    outcomes: list[ReportOutcomeOut]
    available_versions: list[int]
    provenance: ProvenanceMeta
    safety_caveat: str


class ReactionCountItem(BaseModel):
    """Top reaction frequency item."""

    adverse_event_id: UUID | None
    reaction_term: str
    report_count: int


class MonthlyCountItem(BaseModel):
    """Monthly report count item."""

    month: str
    report_count: int


class MissingnessSummary(BaseModel):
    """Explicit missingness counts in the denominator."""

    missing_receive_date_count: int
    missing_country_count: int
    missing_serious_flag_count: int


class SafetySummaryOut(BaseModel):
    """Descriptive safety analytics summary with denominators and caveats."""

    denominator_reports: int
    serious_reports: int
    non_serious_reports: int
    missingness: MissingnessSummary
    top_reactions: list[ReactionCountItem]
    monthly_trend: list[MonthlyCountItem]
    filters_applied: dict[str, Any]
    caveats: list[str]


class SignalComputeRequest(BaseModel):
    """Parameters for computing reproducible PRR/ROR signals."""

    medicine_id: UUID | None = None
    metric_types: list[Literal["PRR", "ROR"]] = Field(default=["PRR", "ROR"], min_length=1)
    min_count: int = Field(default=3, ge=1, le=100)
    min_ratio: float = Field(default=2.0, ge=1.0, le=50.0)
    date_from: date | None = None
    date_to: date | None = None


class SafetySignalOut(BaseModel):
    """Computed statistical disproportionality signal."""

    id: UUID
    analysis_run_id: UUID
    medicine_id: UUID
    medicine_name: str
    adverse_event_id: UUID
    reaction_term: str
    metric_type: str
    a_count: int
    b_count: int
    c_count: int
    d_count: int
    estimate: float | None
    ci_lower_95: float | None
    ci_upper_95: float | None
    threshold_met: bool
    limitations_note: str
    created_at: datetime


class SignalComputeResponse(BaseModel):
    """Result returned when triggering a signal computation run."""

    analysis_run_id: UUID
    denominator_reports: int
    signals_created: int
    signals: list[SafetySignalOut]
    caveats: list[str]


class SafetyExportRequest(BaseModel):
    """Parameters for exporting a reproducible safety summary."""

    format: Literal["json", "csv"] = "json"
    medicine_id: UUID | None = None
    reaction: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    serious: bool | None = None
    analysis_run_id: UUID | None = None


class SafetyExportOut(BaseModel):
    """Reproducible JSON export payload with metadata and caveats."""

    exported_at: datetime
    exported_by_email: str
    filters_applied: dict[str, Any]
    sources: list[ProvenanceMeta]
    summary: SafetySummaryOut
    signals: list[SafetySignalOut]
    caveats: list[str]
