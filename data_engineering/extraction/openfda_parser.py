"""openFDA Drug Event JSON parser into typed staging records."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class ParsedReportDrug(BaseModel):
    """Parsed drug entry from an openFDA safety report."""

    raw_drug_name: str
    rxcuis: list[str] = Field(default_factory=list)
    drug_characterization: str | None = None
    route: str | None = None
    indication: str | None = None


class ParsedReportReaction(BaseModel):
    """Parsed reaction entry from an openFDA safety report."""

    raw_reaction_term: str
    outcome_code: str | None = None


class ParsedReportOutcome(BaseModel):
    """Standardized serious outcome flag."""

    outcome_type: str
    raw_code: str


class ParsedSafetyReport(BaseModel):
    """Typed staging model for one openFDA adverse-event report."""

    external_report_id: str
    report_version: int = 1
    receive_date: date | None = None
    receipt_date: date | None = None
    serious: bool | None = None
    country: str | None = None
    reporter_qualification: str | None = None
    drugs: list[ParsedReportDrug] = Field(default_factory=list)
    reactions: list[ParsedReportReaction] = Field(default_factory=list)
    outcomes: list[ParsedReportOutcome] = Field(default_factory=list)


_CHAR_MAP = {"1": "suspect", "2": "concomitant", "3": "interacting"}
_QUAL_MAP = {
    "1": "physician",
    "2": "pharmacist",
    "3": "other_health_professional",
    "4": "lawyer",
    "5": "consumer",
}
_OUTCOME_FLAGS = {
    "seriousnessdeath": "death",
    "seriousnesshospitalization": "hospitalization",
    "seriousnesslifethreatening": "life_threatening",
    "seriousnessdisabling": "disability",
    "seriousnesscongenitalanomali": "congenital_anomaly",
    "seriousnessother": "other",
}


def parse_fda_date(raw_value: str | None) -> date | None:
    """Parse YYYYMMDD (or YYYYMM / YYYY) FDA date strings safely."""
    if not raw_value:
        return None
    cleaned = str(raw_value).strip()
    if len(cleaned) == 8 and cleaned.isdigit():
        return datetime.strptime(cleaned, "%Y%m%d").date()
    if len(cleaned) == 6 and cleaned.isdigit():
        return datetime.strptime(cleaned + "01", "%Y%m%d").date()
    if len(cleaned) == 4 and cleaned.isdigit():
        return datetime.strptime(cleaned + "0101", "%Y%m%d").date()
    return None


def parse_openfda_report(raw_report: dict[str, Any]) -> ParsedSafetyReport:
    """Convert a single raw openFDA JSON result dict into ParsedSafetyReport."""
    report_id = str(raw_report.get("safetyreportid") or "").strip()
    version_raw = raw_report.get("safetyreportversion")
    try:
        report_version = int(version_raw) if version_raw is not None else 1
    except (TypeError, ValueError):
        report_version = 1

    serious_raw = raw_report.get("serious")
    serious = True if str(serious_raw) == "1" else False if str(serious_raw) == "2" else None

    patient = raw_report.get("patient") or {}
    drugs: list[ParsedReportDrug] = []
    for item in patient.get("drug") or []:
        name = str(item.get("medicinalproduct") or "").strip()
        if not name:
            continue
        openfda_meta = item.get("openfda") or {}
        rxcuis = [str(c).strip() for c in (openfda_meta.get("rxcui") or []) if str(c).strip()]
        char_code = str(item.get("drugcharacterization") or "").strip()
        drugs.append(
            ParsedReportDrug(
                raw_drug_name=name,
                rxcuis=rxcuis,
                drug_characterization=_CHAR_MAP.get(char_code, char_code or None),
                route=str(item.get("drugadministrationroute") or "").strip() or None,
                indication=str(item.get("drugindication") or "").strip() or None,
            )
        )

    reactions: list[ParsedReportReaction] = []
    for item in patient.get("reaction") or []:
        term = str(item.get("reactionmeddrapt") or "").strip()
        if not term:
            continue
        reactions.append(
            ParsedReportReaction(
                raw_reaction_term=term,
                outcome_code=str(item.get("reactionoutcome") or "").strip() or None,
            )
        )

    outcomes: list[ParsedReportOutcome] = []
    for fda_key, outcome_type in _OUTCOME_FLAGS.items():
        if str(raw_report.get(fda_key) or "") == "1":
            outcomes.append(ParsedReportOutcome(outcome_type=outcome_type, raw_code=fda_key))

    primary_source = raw_report.get("primarysource") or {}
    qual_code = str(primary_source.get("qualification") or "").strip()

    return ParsedSafetyReport(
        external_report_id=report_id,
        report_version=report_version,
        receive_date=parse_fda_date(raw_report.get("receivedate")),
        receipt_date=parse_fda_date(raw_report.get("receiptdate")),
        serious=serious,
        country=str(raw_report.get("occurcountry") or "").strip().upper() or None,
        reporter_qualification=_QUAL_MAP.get(qual_code, qual_code or None),
        drugs=drugs,
        reactions=reactions,
        outcomes=outcomes,
    )
