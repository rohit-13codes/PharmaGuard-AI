"""PostgreSQL/SQLAlchemy relational knowledge graph builder (ADR-001)."""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.models.nlp import NlpExtraction  # noqa: E402
from app.models.pharmacovigilance import (  # noqa: E402
    SafetyReport,
    SafetyReportDrug,
    SafetyReportReaction,
    SafetySignal,
)
from app.models.provenance import EvidenceSource  # noqa: E402
from app.models.research import ClinicalTrial, Interaction, Publication  # noqa: E402
from app.models.terminology import AdverseEvent, DrugIngredient, Medicine  # noqa: E402

from knowledge_graph.entities.models import (  # noqa: E402
    GraphEdge,
    GraphNode,
    KnowledgeGraphSubgraph,
)

GRAPH_CAVEATS = [
    "Knowledge graph edges preserve source provenance and evidence type; "
    "spontaneous report links and statistical signals do not imply causality.",
    "NLP-extracted candidate relationships are separated from curated references "
    "and require human validation.",
]


class KnowledgeGraphQueryService:
    """Builds provenance-tagged subgraphs from relational PharmaGuard AI tables."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def build_subgraph(
        self,
        *,
        center_type: str,
        center_id: UUID,
        include_nlp_candidates: bool = False,
        max_neighbors_per_type: int = 15,
    ) -> KnowledgeGraphSubgraph:
        """Assemble a depth-1 provenance-tagged subgraph centered on Medicine or AdverseEvent."""
        nodes: dict[str, GraphNode] = {}
        edges: dict[str, GraphEdge] = {}

        def add_node(node: GraphNode) -> None:
            nodes.setdefault(node.id, node)

        def add_edge(edge: GraphEdge) -> None:
            edges.setdefault(edge.id, edge)

        def add_evidence_source(source: EvidenceSource | None, target_node_id: str) -> None:
            if source is None:
                return
            src_node_id = f"EvidenceSource:{source.id}"
            add_node(
                GraphNode(
                    id=src_node_id,
                    node_type="EvidenceSource",
                    label=f"{source.name} ({source.version})",
                    metadata={"source_key": source.source_key, "version": source.version},
                )
            )
            add_edge(
                GraphEdge(
                    id=f"SUPPORTED_BY:{target_node_id}->{src_node_id}",
                    source=target_node_id,
                    target=src_node_id,
                    edge_type="SUPPORTED_BY",
                    evidence_type="curated_reference",
                    source_version=source.version,
                    review_status="curated",
                )
            )

        sources_by_id = {s.id: s for s in self.session.scalars(select(EvidenceSource))}

        if center_type == "medicine":
            med = self.session.scalar(select(Medicine).where(Medicine.id == center_id))
            if med is None:
                raise KeyError(f"Medicine {center_id} not found")
            center_node_id = f"Medicine:{med.id}"
            add_node(
                GraphNode(
                    id=center_node_id,
                    node_type="Medicine",
                    label=med.preferred_name,
                    metadata={"rxcui": med.rxcui, "tty": med.tty},
                )
            )
            add_evidence_source(sources_by_id.get(med.evidence_source_id), center_node_id)

            # 1. Ingredients
            for ing in list(
                self.session.scalars(
                    select(DrugIngredient)
                    .where(DrugIngredient.medicine_id == med.id)
                    .limit(max_neighbors_per_type)
                )
            ):
                ing_id = f"Ingredient:{ing.id}"
                add_node(
                    GraphNode(
                        id=ing_id,
                        node_type="Ingredient",
                        label=ing.ingredient_name,
                        metadata={"ingredient_rxcui": ing.ingredient_rxcui},
                    )
                )
                add_edge(
                    GraphEdge(
                        id=f"HAS_INGREDIENT:{center_node_id}->{ing_id}",
                        source=center_node_id,
                        target=ing_id,
                        edge_type="HAS_INGREDIENT",
                        evidence_type="terminology_reference",
                        review_status="curated",
                    )
                )

            # 2. Curated Interactions (drug-drug & drug-side-effect)
            inter_rows = list(
                self.session.scalars(
                    select(Interaction)
                    .where(
                        or_(
                            Interaction.medicine_a_id == med.id,
                            Interaction.medicine_b_id == med.id,
                        ),
                        Interaction.is_nlp_candidate.is_(False),
                    )
                    .limit(max_neighbors_per_type)
                )
            )
            for inter in inter_rows:
                src_obj = sources_by_id.get(inter.evidence_source_id)
                if inter.medicine_b_id is not None:
                    other_id = (
                        inter.medicine_b_id
                        if inter.medicine_a_id == med.id
                        else inter.medicine_a_id
                    )
                    other_med = self.session.scalar(select(Medicine).where(Medicine.id == other_id))
                    if other_med is None:
                        continue
                    target_node_id = f"Medicine:{other_med.id}"
                    add_node(
                        GraphNode(
                            id=target_node_id,
                            node_type="Medicine",
                            label=other_med.preferred_name,
                            metadata={"rxcui": other_med.rxcui},
                        )
                    )
                elif inter.adverse_event_id is not None:
                    ae = self.session.scalar(
                        select(AdverseEvent).where(AdverseEvent.id == inter.adverse_event_id)
                    )
                    if ae is None:
                        continue
                    target_node_id = f"AdverseEvent:{ae.id}"
                    add_node(
                        GraphNode(
                            id=target_node_id,
                            node_type="AdverseEvent",
                            label=ae.preferred_term,
                        )
                    )
                else:
                    continue

                add_edge(
                    GraphEdge(
                        id=f"HAS_DOCUMENTED_INTERACTION:{center_node_id}->{target_node_id}:{inter.id}",
                        source=center_node_id,
                        target=target_node_id,
                        edge_type="HAS_DOCUMENTED_INTERACTION",
                        evidence_type="curated_reference",
                        source_version=src_obj.version if src_obj else None,
                        review_status=inter.review_status,
                        metadata={
                            "classification": inter.classification,
                            "evidence_text": inter.evidence_text,
                        },
                    )
                )
                add_evidence_source(src_obj, target_node_id)

            # 3. Statistical Signals & Spontaneous Reported Reactions
            signal_rows = list(
                self.session.execute(
                    select(SafetySignal, AdverseEvent)
                    .join(AdverseEvent, AdverseEvent.id == SafetySignal.adverse_event_id)
                    .where(SafetySignal.medicine_id == med.id)
                    .order_by(SafetySignal.a_count.desc())
                    .limit(max_neighbors_per_type)
                )
            )
            for sig, ae in signal_rows:
                ae_node_id = f"AdverseEvent:{ae.id}"
                add_node(
                    GraphNode(id=ae_node_id, node_type="AdverseEvent", label=ae.preferred_term)
                )
                add_edge(
                    GraphEdge(
                        id=f"HAS_REPORTED_REACTION:{center_node_id}->{ae_node_id}:{sig.metric_type}",
                        source=center_node_id,
                        target=ae_node_id,
                        edge_type="HAS_REPORTED_REACTION",
                        evidence_type="statistical_signal",
                        review_status="statistical_only",
                        metadata={
                            "metric_type": sig.metric_type,
                            "a_count": sig.a_count,
                            "estimate": sig.estimate,
                            "threshold_met": sig.threshold_met,
                        },
                    )
                )

            # Fallback spontaneous co-mentions if no signals computed yet
            if not signal_rows:
                ae_rows = list(
                    self.session.execute(
                        select(AdverseEvent, func.count(SafetyReport.id))
                        .join(
                            SafetyReportReaction,
                            SafetyReportReaction.adverse_event_id == AdverseEvent.id,
                        )
                        .join(
                            SafetyReport, SafetyReport.id == SafetyReportReaction.safety_report_id
                        )
                        .join(
                            SafetyReportDrug,
                            SafetyReportDrug.safety_report_id == SafetyReport.id,
                        )
                        .where(
                            SafetyReportDrug.medicine_id == med.id,
                            SafetyReport.is_latest_version.is_(True),
                        )
                        .group_by(AdverseEvent.id)
                        .limit(max_neighbors_per_type)
                    )
                )
                for ae, rep_count in ae_rows:
                    ae_node_id = f"AdverseEvent:{ae.id}"
                    add_node(
                        GraphNode(id=ae_node_id, node_type="AdverseEvent", label=ae.preferred_term)
                    )
                    add_edge(
                        GraphEdge(
                            id=f"HAS_REPORTED_REACTION:{center_node_id}->{ae_node_id}:spontaneous",
                            source=center_node_id,
                            target=ae_node_id,
                            edge_type="HAS_REPORTED_REACTION",
                            evidence_type="spontaneous_report",
                            review_status="unverified_spontaneous",
                            metadata={"report_count": rep_count},
                        )
                    )

            # 4. Literature & Clinical Trials matching medicine name
            med_pat = f"%{med.normalized_key}%"
            for pub in list(
                self.session.scalars(
                    select(Publication)
                    .where(
                        or_(
                            func.lower(Publication.title).like(med_pat),
                            func.lower(func.coalesce(Publication.abstract, "")).like(med_pat),
                        )
                    )
                    .limit(max_neighbors_per_type)
                )
            ):
                pub_node_id = f"Publication:{pub.id}"
                add_node(
                    GraphNode(
                        id=pub_node_id,
                        node_type="Publication",
                        label=pub.title,
                        metadata={"pmid": pub.pmid, "source_url": pub.source_url},
                    )
                )
                add_edge(
                    GraphEdge(
                        id=f"DISCUSSES:{pub_node_id}->{center_node_id}",
                        source=pub_node_id,
                        target=center_node_id,
                        edge_type="DISCUSSES",
                        evidence_type="literature",
                        review_status="peer_reviewed",
                    )
                )

            for trial in list(self.session.scalars(select(ClinicalTrial).limit(100))):
                haystack = " ".join([trial.title, *trial.interventions]).lower()
                if med.normalized_key in haystack:
                    trial_node_id = f"ClinicalTrial:{trial.id}"
                    add_node(
                        GraphNode(
                            id=trial_node_id,
                            node_type="ClinicalTrial",
                            label=f"{trial.nct_id}: {trial.title}",
                            metadata={"status": trial.status, "source_url": trial.source_url},
                        )
                    )
                    add_edge(
                        GraphEdge(
                            id=f"STUDIED_IN:{center_node_id}->{trial_node_id}",
                            source=center_node_id,
                            target=trial_node_id,
                            edge_type="STUDIED_IN",
                            evidence_type="clinical_trial",
                            review_status=trial.status.lower(),
                        )
                    )

            # 5. Optional NLP Candidate Relationships (strictly flagged)
            if include_nlp_candidates:
                for ext in list(
                    self.session.scalars(
                        select(NlpExtraction)
                        .where(
                            NlpExtraction.normalized_medicine_id == med.id,
                            NlpExtraction.entity_type == "RELATION",
                            NlpExtraction.normalized_adverse_event_id.is_not(None),
                        )
                        .limit(max_neighbors_per_type)
                    )
                ):
                    ae = self.session.scalar(
                        select(AdverseEvent).where(
                            AdverseEvent.id == ext.normalized_adverse_event_id
                        )
                    )
                    if ae is None:
                        continue
                    ae_node_id = f"AdverseEvent:{ae.id}"
                    add_node(
                        GraphNode(id=ae_node_id, node_type="AdverseEvent", label=ae.preferred_term)
                    )
                    add_edge(
                        GraphEdge(
                            id=f"HAS_REPORTED_REACTION:{center_node_id}->{ae_node_id}:nlp:{ext.id}",
                            source=center_node_id,
                            target=ae_node_id,
                            edge_type="HAS_REPORTED_REACTION",
                            evidence_type="nlp_candidate",
                            source_version=f"{ext.model_name}:{ext.model_version}",
                            review_status=ext.review_status,
                            is_nlp_candidate=True,
                            metadata={"confidence": ext.confidence, "negated": ext.negated},
                        )
                    )

        elif center_type == "adverse_event":
            ae = self.session.scalar(select(AdverseEvent).where(AdverseEvent.id == center_id))
            if ae is None:
                raise KeyError(f"AdverseEvent {center_id} not found")
            center_node_id = f"AdverseEvent:{ae.id}"
            add_node(
                GraphNode(id=center_node_id, node_type="AdverseEvent", label=ae.preferred_term)
            )

            for inter in list(
                self.session.scalars(
                    select(Interaction)
                    .where(
                        Interaction.adverse_event_id == ae.id,
                        Interaction.is_nlp_candidate.is_(False),
                    )
                    .limit(max_neighbors_per_type)
                )
            ):
                med = self.session.scalar(
                    select(Medicine).where(Medicine.id == inter.medicine_a_id)
                )
                if med is None:
                    continue
                med_node_id = f"Medicine:{med.id}"
                add_node(GraphNode(id=med_node_id, node_type="Medicine", label=med.preferred_name))
                src_obj = sources_by_id.get(inter.evidence_source_id)
                add_edge(
                    GraphEdge(
                        id=f"HAS_DOCUMENTED_INTERACTION:{med_node_id}->{center_node_id}:{inter.id}",
                        source=med_node_id,
                        target=center_node_id,
                        edge_type="HAS_DOCUMENTED_INTERACTION",
                        evidence_type="curated_reference",
                        source_version=src_obj.version if src_obj else None,
                        review_status=inter.review_status,
                    )
                )
        else:
            raise ValueError(f"Unsupported center_type: {center_type}")

        edge_counts = Counter(edge.edge_type for edge in edges.values())
        return KnowledgeGraphSubgraph(
            center_node_id=center_node_id,
            nodes=list(nodes.values()),
            edges=list(edges.values()),
            counts_by_edge_type=dict(edge_counts),
            caveats=list(GRAPH_CAVEATS),
        )
