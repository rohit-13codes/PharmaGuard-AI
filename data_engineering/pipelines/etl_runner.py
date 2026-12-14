"""Repeatable, idempotent ETL loaders for RxNorm and openFDA raw artifacts."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

# Allow importing backend ORM models cleanly when executed from repo root.
_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.models.pharmacovigilance import (  # noqa: E402
    SafetyReport,
    SafetyReportDrug,
    SafetyReportOutcome,
    SafetyReportReaction,
)
from app.models.provenance import EvidenceSource, PipelineRun  # noqa: E402
from app.models.terminology import AdverseEvent, DrugIdentifier, Medicine  # noqa: E402

from data_engineering.catalogue import DatasetCatalogueEntry  # noqa: E402
from data_engineering.extraction.openfda_parser import parse_openfda_report  # noqa: E402
from data_engineering.extraction.rxnorm_parser import parse_rxnorm_drugs_payload  # noqa: E402
from data_engineering.transformation.normalizer import (  # noqa: E402
    extract_base_medicine_key,
    normalize_key,
)
from data_engineering.validation.quality_checks import (  # noqa: E402
    QualityProfile,
    validate_safety_report,
)


def _get_or_create_evidence_source(
    session: Session,
    entry: DatasetCatalogueEntry,
    *,
    raw_location: str,
    checksum_sha256: str | None = None,
) -> EvidenceSource:
    stmt = select(EvidenceSource).where(
        EvidenceSource.source_key == entry.source_key,
        EvidenceSource.version == entry.version_or_release_date,
    )
    existing = session.scalar(stmt)
    if existing is not None:
        return existing

    source = EvidenceSource(
        source_key=entry.source_key,
        name=entry.source_name,
        owner=entry.owner,
        official_url=entry.official_url,
        license_name=entry.license_name,
        license_url=entry.license_url,
        version=entry.version_or_release_date,
        retrieved_at=datetime.now(UTC),
        checksum_sha256=checksum_sha256,
        raw_location=raw_location,
        limitations=entry.known_limitations,
    )
    session.add(source)
    session.flush()
    return source


def _resolve_or_create_medicine_from_rxnorm(
    session: Session,
    *,
    rxcui: str,
    preferred_name: str,
    tty: str | None,
    is_generic: bool,
    evidence_source_id,
) -> Medicine:
    existing = session.scalar(select(Medicine).where(Medicine.rxcui == rxcui))
    if existing is not None:
        return existing

    key = normalize_key(preferred_name)
    by_key = session.scalar(select(Medicine).where(Medicine.normalized_key == key))
    if by_key is not None:
        if not by_key.rxcui:
            by_key.rxcui = rxcui
            by_key.tty = tty
        return by_key

    med = Medicine(
        preferred_name=preferred_name,
        normalized_key=key,
        rxcui=rxcui,
        tty=tty,
        is_generic=is_generic,
        evidence_source_id=evidence_source_id,
    )
    session.add(med)
    session.flush()
    session.add(
        DrugIdentifier(
            medicine_id=med.id,
            id_type="RxCUI",
            id_value=rxcui,
            source_name="RxNorm",
        )
    )
    return med


def _match_medicine_for_report_drug(
    session: Session,
    *,
    raw_drug_name: str,
    rxcuis: list[str],
) -> tuple[Medicine | None, float | None, str | None]:
    for rxcui in rxcuis:
        med = session.scalar(select(Medicine).where(Medicine.rxcui == rxcui))
        if med is not None:
            return med, 1.0, "rxcui_exact"

    exact_key = normalize_key(raw_drug_name)
    med = session.scalar(select(Medicine).where(Medicine.normalized_key == exact_key))
    if med is not None:
        return med, 0.95, "lexical_exact"

    base_key = extract_base_medicine_key(raw_drug_name)
    if base_key != exact_key:
        med = session.scalar(select(Medicine).where(Medicine.normalized_key == base_key))
        if med is not None:
            return med, 0.85, "lexical_base"

    return None, None, "unmapped"


def _get_or_create_adverse_event(session: Session, raw_term: str) -> AdverseEvent:
    key = normalize_key(raw_term)
    existing = session.scalar(select(AdverseEvent).where(AdverseEvent.normalized_key == key))
    if existing is not None:
        return existing

    ae = AdverseEvent(
        preferred_term=raw_term.strip(),
        normalized_key=key,
        source_vocabulary="openfda_pt",
    )
    session.add(ae)
    session.flush()
    return ae


def run_rxnorm_etl(
    session: Session,
    *,
    entry: DatasetCatalogueEntry,
    raw_run_dir: Path,
    etl_run_id: str,
) -> PipelineRun:
    """Idempotently load raw RxNorm JSON files into normalized Medicine tables."""
    existing_run = session.scalar(
        select(PipelineRun).where(PipelineRun.external_run_id == etl_run_id)
    )
    if existing_run is not None:
        return existing_run

    source = _get_or_create_evidence_source(session, entry, raw_location=str(raw_run_dir))
    run = PipelineRun(
        evidence_source_id=source.id,
        pipeline_name="rxnorm_etl",
        external_run_id=etl_run_id,
        status="running",
        parameters={"raw_run_dir": str(raw_run_dir)},
    )
    session.add(run)
    session.flush()

    json_files = sorted(p for p in raw_run_dir.glob("*.json") if not p.name.endswith(".meta.json"))
    raw_count = 0
    validated_count = 0
    for path in json_files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        concepts = parse_rxnorm_drugs_payload(payload)
        raw_count += len(concepts)
        for concept in concepts:
            _resolve_or_create_medicine_from_rxnorm(
                session,
                rxcui=concept.rxcui,
                preferred_name=concept.preferred_name,
                tty=concept.tty,
                is_generic=concept.is_generic,
                evidence_source_id=source.id,
            )
            validated_count += 1

    run.raw_count = raw_count
    run.processed_count = raw_count
    run.validated_count = validated_count
    run.status = "succeeded"
    run.finished_at = datetime.now(UTC)
    session.flush()
    return run


def run_openfda_etl(
    session: Session,
    *,
    entry: DatasetCatalogueEntry,
    raw_run_dir: Path,
    etl_run_id: str,
) -> PipelineRun:
    """Idempotently parse, validate, deduplicate, and load raw openFDA JSON pages."""
    existing_run = session.scalar(
        select(PipelineRun).where(PipelineRun.external_run_id == etl_run_id)
    )
    if existing_run is not None:
        return existing_run

    source = _get_or_create_evidence_source(session, entry, raw_location=str(raw_run_dir))
    run = PipelineRun(
        evidence_source_id=source.id,
        pipeline_name="openfda_etl",
        external_run_id=etl_run_id,
        status="running",
        parameters={"raw_run_dir": str(raw_run_dir)},
    )
    session.add(run)
    session.flush()

    profile = QualityProfile()
    rejected_reasons: list[dict[str, Any]] = []
    json_files = sorted(p for p in raw_run_dir.glob("*.json") if not p.name.endswith(".meta.json"))

    for path in json_files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        for raw_item in payload.get("results") or []:
            profile.raw_count += 1
            parsed = parse_openfda_report(raw_item)
            outcome = validate_safety_report(parsed)
            if not outcome.is_valid:
                profile.rejected_count += 1
                rejected_reasons.append(
                    {
                        "external_report_id": parsed.external_report_id,
                        "reasons": outcome.reasons,
                    }
                )
                continue

            profile.processed_count += 1
            if parsed.receive_date is None:
                profile.missing_receive_date_count += 1
            if parsed.country is None:
                profile.missing_country_count += 1

            existing_exact = session.scalar(
                select(SafetyReport).where(
                    SafetyReport.evidence_source_id == source.id,
                    SafetyReport.external_report_id == parsed.external_report_id,
                    SafetyReport.report_version == parsed.report_version,
                )
            )
            if existing_exact is not None:
                profile.already_loaded_count += 1
                continue

            prior_versions = list(
                session.scalars(
                    select(SafetyReport).where(
                        SafetyReport.evidence_source_id == source.id,
                        SafetyReport.external_report_id == parsed.external_report_id,
                    )
                )
            )
            parent_id = None
            is_latest = True
            for prior in prior_versions:
                if prior.report_version < parsed.report_version:
                    if prior.is_latest_version:
                        prior.is_latest_version = False
                        profile.superseded_count += 1
                    parent_id = prior.id
                elif prior.report_version > parsed.report_version:
                    is_latest = False

            report_row = SafetyReport(
                evidence_source_id=source.id,
                pipeline_run_id=run.id,
                external_report_id=parsed.external_report_id,
                report_version=parsed.report_version,
                is_latest_version=is_latest,
                parent_report_id=parent_id,
                receive_date=parsed.receive_date,
                receipt_date=parsed.receipt_date,
                serious=parsed.serious,
                country=parsed.country,
                reporter_qualification=parsed.reporter_qualification,
                raw_payload_ref=path.name,
            )
            session.add(report_row)
            session.flush()

            for drug in parsed.drugs:
                profile.total_drug_mentions += 1
                med, conf, method = _match_medicine_for_report_drug(
                    session,
                    raw_drug_name=drug.raw_drug_name,
                    rxcuis=drug.rxcuis,
                )
                if med is not None:
                    profile.mapped_drug_mentions += 1
                session.add(
                    SafetyReportDrug(
                        safety_report_id=report_row.id,
                        medicine_id=med.id if med else None,
                        raw_drug_name=drug.raw_drug_name,
                        drug_characterization=drug.drug_characterization,
                        route=drug.route,
                        indication=drug.indication,
                        mapping_confidence=conf,
                        mapping_method=method,
                    )
                )

            for reaction in parsed.reactions:
                ae = _get_or_create_adverse_event(session, reaction.raw_reaction_term)
                session.add(
                    SafetyReportReaction(
                        safety_report_id=report_row.id,
                        adverse_event_id=ae.id,
                        raw_reaction_term=reaction.raw_reaction_term,
                        outcome_code=reaction.outcome_code,
                        mapping_confidence=1.0,
                    )
                )

            for out in parsed.outcomes:
                session.add(
                    SafetyReportOutcome(
                        safety_report_id=report_row.id,
                        outcome_type=out.outcome_type,
                        raw_code=out.raw_code,
                    )
                )

            profile.validated_count += 1

    run.raw_count = profile.raw_count
    run.processed_count = profile.processed_count
    run.validated_count = profile.validated_count
    run.rejected_count = profile.rejected_count
    run.superseded_count = profile.superseded_count
    run.parameters = {
        "raw_run_dir": str(raw_run_dir),
        "drug_mapping_coverage": profile.drug_mapping_coverage,
        "already_loaded_count": profile.already_loaded_count,
        "missing_receive_date_count": profile.missing_receive_date_count,
        "missing_country_count": profile.missing_country_count,
        "reconciles": profile.reconciles(),
        "rejected_sample": rejected_reasons[:20],
    }
    run.status = "succeeded"
    run.finished_at = datetime.now(UTC)
    session.flush()
    return run
