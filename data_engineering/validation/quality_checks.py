"""Automated data-quality gates matching Blueprint §8.3."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from data_engineering.extraction.openfda_parser import ParsedSafetyReport


class ValidationOutcome(BaseModel):
    """Result of validating a single parsed safety report."""

    is_valid: bool
    reasons: list[str] = Field(default_factory=list)


class QualityProfile(BaseModel):
    """Aggregate DQ metrics recorded per pipeline_runs record."""

    raw_count: int = 0
    processed_count: int = 0
    validated_count: int = 0
    rejected_count: int = 0
    superseded_count: int = 0
    already_loaded_count: int = 0
    missing_receive_date_count: int = 0
    missing_country_count: int = 0
    total_drug_mentions: int = 0
    mapped_drug_mentions: int = 0

    @property
    def drug_mapping_coverage(self) -> float:
        """Fraction of drug mentions mapped to a normalized medicine record."""
        if self.total_drug_mentions == 0:
            return 0.0
        return round(self.mapped_drug_mentions / self.total_drug_mentions, 4)

    def reconciles(self) -> bool:
        """Verify DQ-08 zone count reconciliation."""
        return (
            self.raw_count == self.processed_count + self.rejected_count
            and self.processed_count >= self.validated_count + self.already_loaded_count
        )


def validate_safety_report(
    report: ParsedSafetyReport,
    *,
    reference_utc: datetime | None = None,
) -> ValidationOutcome:
    """Run DQ-01 and DQ-02 checks on a parsed safety report."""
    reasons: list[str] = []
    ref_date = (reference_utc or datetime.now(UTC)).date()

    if not report.external_report_id:
        reasons.append("DQ-01: missing external_report_id")
    if report.report_version < 1:
        reasons.append("DQ-01: report_version must be >= 1")
    if not report.drugs:
        reasons.append("DQ-01: report contains zero drug entries")
    if not report.reactions:
        reasons.append("DQ-01: report contains zero reaction entries")
    if report.receive_date and report.receive_date > ref_date:
        reasons.append("DQ-02: receive_date is in the future")
    if report.receipt_date and report.receipt_date > ref_date:
        reasons.append("DQ-02: receipt_date is in the future")

    return ValidationOutcome(is_valid=len(reasons) == 0, reasons=reasons)
