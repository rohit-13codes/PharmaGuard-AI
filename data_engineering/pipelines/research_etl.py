"""Idempotent ETL loaders for PubMed XML and ClinicalTrials.gov v2 JSON."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.models.provenance import PipelineRun  # noqa: E402
from app.models.research import ClinicalTrial, Publication  # noqa: E402

from data_engineering.catalogue import DatasetCatalogueEntry  # noqa: E402
from data_engineering.extraction.research_parsers import (  # noqa: E402
    parse_clinicaltrials_studies_payload,
    parse_pubmed_xml,
)
from data_engineering.pipelines.etl_runner import _get_or_create_evidence_source  # noqa: E402


def run_pubmed_etl(
    session: Session,
    *,
    entry: DatasetCatalogueEntry,
    raw_run_dir: Path,
    etl_run_id: str,
) -> PipelineRun:
    """Idempotently parse and load PubMed articles.xml into publications table."""
    existing_run = session.scalar(
        select(PipelineRun).where(PipelineRun.external_run_id == etl_run_id)
    )
    if existing_run is not None:
        return existing_run

    source = _get_or_create_evidence_source(session, entry, raw_location=str(raw_run_dir))
    run = PipelineRun(
        evidence_source_id=source.id,
        pipeline_name="pubmed_etl",
        external_run_id=etl_run_id,
        status="running",
        parameters={"raw_run_dir": str(raw_run_dir)},
    )
    session.add(run)
    session.flush()

    raw_count = 0
    validated_count = 0
    already_loaded = 0

    for xml_path in sorted(raw_run_dir.glob("*.xml")):
        pubs = parse_pubmed_xml(xml_path.read_bytes())
        raw_count += len(pubs)
        for pub in pubs:
            existing = session.scalar(select(Publication).where(Publication.pmid == pub.pmid))
            if existing is not None:
                already_loaded += 1
                continue
            session.add(
                Publication(
                    evidence_source_id=source.id,
                    pmid=pub.pmid,
                    pmcid=pub.pmcid,
                    doi=pub.doi,
                    title=pub.title,
                    abstract=pub.abstract,
                    journal=pub.journal,
                    pub_date=pub.pub_date,
                    authors=pub.authors,
                    license_info=entry.license_name,
                    source_url=pub.source_url,
                    is_open_access=pub.is_open_access,
                )
            )
            validated_count += 1

    run.raw_count = raw_count
    run.processed_count = raw_count
    run.validated_count = validated_count
    run.parameters = {
        "raw_run_dir": str(raw_run_dir),
        "already_loaded_count": already_loaded,
    }
    run.status = "succeeded"
    run.finished_at = datetime.now(UTC)
    session.flush()
    return run


def run_clinicaltrials_etl(
    session: Session,
    *,
    entry: DatasetCatalogueEntry,
    raw_run_dir: Path,
    etl_run_id: str,
) -> PipelineRun:
    """Idempotently parse and load ClinicalTrials.gov JSON pages into clinical_trials table."""
    existing_run = session.scalar(
        select(PipelineRun).where(PipelineRun.external_run_id == etl_run_id)
    )
    if existing_run is not None:
        return existing_run

    source = _get_or_create_evidence_source(session, entry, raw_location=str(raw_run_dir))
    run = PipelineRun(
        evidence_source_id=source.id,
        pipeline_name="clinicaltrials_etl",
        external_run_id=etl_run_id,
        status="running",
        parameters={"raw_run_dir": str(raw_run_dir)},
    )
    session.add(run)
    session.flush()

    raw_count = 0
    validated_count = 0
    updated_count = 0

    json_files = sorted(p for p in raw_run_dir.glob("*.json") if not p.name.endswith(".meta.json"))
    for json_path in json_files:
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        studies = parse_clinicaltrials_studies_payload(payload)
        raw_count += len(studies)
        for st in studies:
            existing = session.scalar(
                select(ClinicalTrial).where(ClinicalTrial.nct_id == st["nct_id"])
            )
            if existing is not None:
                existing.status = st["status"]
                existing.has_posted_results = st["has_posted_results"]
                updated_count += 1
                continue
            session.add(
                ClinicalTrial(
                    evidence_source_id=source.id,
                    nct_id=st["nct_id"],
                    title=st["title"],
                    status=st["status"],
                    phase=st["phase"],
                    conditions=st["conditions"],
                    interventions=st["interventions"],
                    has_posted_results=st["has_posted_results"],
                    start_date=st["start_date"],
                    completion_date=st["completion_date"],
                    source_url=st["source_url"],
                )
            )
            validated_count += 1

    run.raw_count = raw_count
    run.processed_count = raw_count
    run.validated_count = validated_count
    run.parameters = {
        "raw_run_dir": str(raw_run_dir),
        "updated_count": updated_count,
    }
    run.status = "succeeded"
    run.finished_at = datetime.now(UTC)
    session.flush()
    return run
