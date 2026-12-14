"""Idempotent ETL loader for SIDER curated drug-side-effect evidence."""

from __future__ import annotations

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
from app.models.research import Interaction  # noqa: E402
from app.models.terminology import AdverseEvent, DrugIdentifier, Medicine  # noqa: E402

from data_engineering.catalogue import DatasetCatalogueEntry  # noqa: E402
from data_engineering.extraction.sider_parser import (  # noqa: E402
    parse_sider_drug_names,
    parse_sider_side_effects,
)
from data_engineering.pipelines.etl_runner import _get_or_create_evidence_source  # noqa: E402
from data_engineering.transformation.normalizer import normalize_key  # noqa: E402


def _resolve_medicine(session: Session, drug_name: str, stitch_id: str, source_id) -> Medicine:
    key = normalize_key(drug_name)
    med = session.scalar(select(Medicine).where(Medicine.normalized_key == key))
    if med is None:
        med = Medicine(
            preferred_name=drug_name,
            normalized_key=key,
            evidence_source_id=source_id,
        )
        session.add(med)
        session.flush()

    existing_ident = session.scalar(
        select(DrugIdentifier).where(
            DrugIdentifier.medicine_id == med.id,
            DrugIdentifier.id_type == "STITCH",
            DrugIdentifier.id_value == stitch_id,
        )
    )
    if existing_ident is None:
        session.add(
            DrugIdentifier(
                medicine_id=med.id,
                id_type="STITCH",
                id_value=stitch_id,
                source_name="SIDER",
            )
        )
    return med


def _resolve_adverse_event(session: Session, side_effect_name: str, umls_id: str) -> AdverseEvent:
    key = normalize_key(side_effect_name)
    ae = session.scalar(select(AdverseEvent).where(AdverseEvent.normalized_key == key))
    if ae is None:
        ae = AdverseEvent(
            preferred_term=side_effect_name,
            normalized_key=key,
            meddra_pt_code=umls_id or None,
            source_vocabulary="sider_meddra_pt",
        )
        session.add(ae)
        session.flush()
    return ae


def run_sider_etl(
    session: Session,
    *,
    entry: DatasetCatalogueEntry,
    raw_run_dir: Path,
    etl_run_id: str,
    max_records: int | None = None,
) -> PipelineRun:
    """Idempotently load SIDER curated drug-side-effect records into interactions."""
    existing_run = session.scalar(
        select(PipelineRun).where(PipelineRun.external_run_id == etl_run_id)
    )
    if existing_run is not None:
        return existing_run

    source = _get_or_create_evidence_source(session, entry, raw_location=str(raw_run_dir))
    run = PipelineRun(
        evidence_source_id=source.id,
        pipeline_name="sider_etl",
        external_run_id=etl_run_id,
        status="running",
        parameters={"raw_run_dir": str(raw_run_dir)},
    )
    session.add(run)
    session.flush()

    drug_names_file = raw_run_dir / "drug_names.tsv"
    se_file = (
        raw_run_dir / "meddra_all_se.tsv.gz"
        if (raw_run_dir / "meddra_all_se.tsv.gz").exists()
        else raw_run_dir / "meddra_all_se.tsv"
    )
    if not drug_names_file.exists() or not se_file.exists():
        raise FileNotFoundError(
            "SIDER raw_run_dir must contain drug_names.tsv and meddra_all_se.tsv(.gz)."
        )

    names = parse_sider_drug_names(drug_names_file)
    pairs = parse_sider_side_effects(se_file, drug_names=names, max_records=max_records)

    validated_count = 0
    already_loaded = 0
    for pair in pairs:
        med = _resolve_medicine(session, pair.drug_name, pair.stitch_compound_id, source.id)
        ae = _resolve_adverse_event(session, pair.side_effect_name, pair.umls_concept_id)

        existing = session.scalar(
            select(Interaction).where(
                Interaction.evidence_source_id == source.id,
                Interaction.medicine_a_id == med.id,
                Interaction.adverse_event_id == ae.id,
                Interaction.interaction_type == "drug_side_effect",
            )
        )
        if existing is not None:
            already_loaded += 1
            continue

        session.add(
            Interaction(
                evidence_source_id=source.id,
                medicine_a_id=med.id,
                medicine_b_id=None,
                adverse_event_id=ae.id,
                interaction_type="drug_side_effect",
                classification="label_documented_side_effect",
                evidence_text=(
                    f"SIDER {entry.version_or_release_date}: {pair.drug_name} "
                    f"label-associated term '{pair.side_effect_name}' "
                    f"(UMLS {pair.umls_concept_id})."
                ),
                review_status="curated",
                is_nlp_candidate=False,
                limitations=entry.known_limitations,
            )
        )
        validated_count += 1

    run.raw_count = len(pairs)
    run.processed_count = len(pairs)
    run.validated_count = validated_count
    run.parameters = {
        "raw_run_dir": str(raw_run_dir),
        "already_loaded_count": already_loaded,
    }
    run.status = "succeeded"
    run.finished_at = datetime.now(UTC)
    session.flush()
    return run
