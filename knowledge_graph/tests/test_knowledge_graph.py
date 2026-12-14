"""Tests for PostgreSQL-backed KnowledgeGraphQueryService."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models import (  # noqa: E402
    AdverseEvent,
    Base,
    ClinicalTrial,
    DrugIngredient,
    EvidenceSource,
    Interaction,
    Medicine,
    NlpExtraction,
    Publication,
    SafetySignal,
)
from app.models.provenance import AnalysisRun  # noqa: E402

from knowledge_graph.queries.graph_builder import KnowledgeGraphQueryService  # noqa: E402


def test_knowledge_graph_builds_provenance_edges_and_separates_nlp_candidates(
    tmp_path: Path,
) -> None:
    engine = create_engine(f"sqlite:///{(tmp_path / 'kg.db').as_posix()}")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        src = EvidenceSource(
            source_key="sider",
            name="SIDER",
            owner="EMBL",
            official_url="https://sideeffects.embl.de/download/",
            license_name="CC BY-NC-SA",
            version="4.1",
        )
        session.add(src)
        session.flush()

        med = Medicine(
            preferred_name="Ibuprofen",
            normalized_key="ibuprofen",
            rxcui="5640",
            evidence_source_id=src.id,
        )
        med_warfarin = Medicine(preferred_name="Warfarin", normalized_key="warfarin", rxcui="11289")
        ae = AdverseEvent(preferred_term="Gastric Ulcer", normalized_key="gastric ulcer")
        ae_nlp = AdverseEvent(preferred_term="Dizziness", normalized_key="dizziness")
        session.add_all([med, med_warfarin, ae, ae_nlp])
        session.flush()

        session.add(DrugIngredient(medicine_id=med.id, ingredient_name="Ibuprofen"))
        session.add(
            Interaction(
                evidence_source_id=src.id,
                medicine_a_id=med.id,
                medicine_b_id=med_warfarin.id,
                interaction_type="curated_ddi",
                classification="major_bleeding_risk",
                evidence_text="Curated NSAID + anticoagulant interaction.",
                review_status="curated",
                is_nlp_candidate=False,
            )
        )
        run = AnalysisRun(run_type="prr_ror", status="succeeded")
        session.add(run)
        session.flush()
        session.add(
            SafetySignal(
                analysis_run_id=run.id,
                medicine_id=med.id,
                adverse_event_id=ae.id,
                metric_type="PRR",
                a_count=5,
                b_count=10,
                c_count=2,
                d_count=100,
                estimate=2.5,
                threshold_met=True,
                limitations_note="Statistical only.",
            )
        )
        session.add(
            Publication(
                evidence_source_id=src.id,
                pmid="39000111",
                title="Ibuprofen safety study",
                source_url="https://pubmed.ncbi.nlm.nih.gov/39000111/",
            )
        )
        session.add(
            ClinicalTrial(
                evidence_source_id=src.id,
                nct_id="NCT01234567",
                title="Ibuprofen Phase 3 Trial",
                status="COMPLETED",
                interventions=["Ibuprofen"],
                source_url="https://clinicaltrials.gov/study/NCT01234567",
            )
        )
        session.add(
            NlpExtraction(
                source_text="Ibuprofen caused dizziness.",
                entity_type="RELATION",
                text_span="Ibuprofen -> dizziness",
                char_start=0,
                char_end=20,
                normalized_medicine_id=med.id,
                normalized_adverse_event_id=ae_nlp.id,
                relation_type="ASSOCIATED_WITH_EVENT",
                subject_span="Ibuprofen",
                object_span="dizziness",
                negated=False,
                model_name="baseline",
                model_version="0.1.0",
                confidence=0.75,
                review_status="candidate",
            )
        )
        session.commit()

        service = KnowledgeGraphQueryService(session)
        subgraph_clean = service.build_subgraph(
            center_type="medicine",
            center_id=med.id,
            include_nlp_candidates=False,
        )
        assert all(not e.is_nlp_candidate for e in subgraph_clean.edges)
        assert all(not e.implies_causality for e in subgraph_clean.edges)
        assert {
            "HAS_INGREDIENT",
            "HAS_DOCUMENTED_INTERACTION",
            "HAS_REPORTED_REACTION",
            "DISCUSSES",
            "STUDIED_IN",
            "SUPPORTED_BY",
        } <= set(subgraph_clean.counts_by_edge_type.keys())

        subgraph_with_nlp = service.build_subgraph(
            center_type="medicine",
            center_id=med.id,
            include_nlp_candidates=True,
        )
        nlp_edges = [e for e in subgraph_with_nlp.edges if e.is_nlp_candidate]
        assert len(nlp_edges) == 1
        assert nlp_edges[0].evidence_type == "nlp_candidate"

        with pytest.raises(KeyError):
            service.build_subgraph(center_type="medicine", center_id=run.id)

    engine.dispose()
