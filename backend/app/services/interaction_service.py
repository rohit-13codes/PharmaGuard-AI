"""Drug interaction intelligence and Knowledge Graph service."""

from __future__ import annotations

import sys
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from knowledge_graph.entities.models import KnowledgeGraphSubgraph  # noqa: E402
from knowledge_graph.queries.graph_builder import KnowledgeGraphQueryService  # noqa: E402

from app.repositories import interaction_repository  # noqa: E402
from app.schemas.common import ProvenanceMeta  # noqa: E402
from app.schemas.interactions import (  # noqa: E402
    InteractionOut,
    InteractionSearchResponse,
    NlpInteractionCandidateOut,
)

INTERACTION_CAVEAT = (
    "Co-mention or co-prescription in a report or article does not establish a "
    "drug interaction. No clinically actionable warning is generated from "
    "unvalidated NLP text extractions."
)


def search_interactions(
    session: Session,
    *,
    medicine_a: UUID | None,
    medicine_b: UUID | None,
    query: str | None,
    include_nlp_candidates: bool,
    page: int,
    page_size: int,
) -> InteractionSearchResponse:
    """Return curated drug interactions strictly separate from NLP candidate co-mentions."""
    rows, total = interaction_repository.search_curated_interactions(
        session,
        medicine_a=medicine_a,
        medicine_b=medicine_b,
        query=query,
        page=page,
        page_size=page_size,
    )
    meds, aes, sources = interaction_repository.load_lookup_maps(session)

    curated: list[InteractionOut] = []
    for row in rows:
        src = sources.get(row.evidence_source_id)
        curated.append(
            InteractionOut(
                id=row.id,
                medicine_a_id=row.medicine_a_id,
                medicine_a_name=meds.get(row.medicine_a_id, str(row.medicine_a_id)),
                medicine_b_id=row.medicine_b_id,
                medicine_b_name=meds.get(row.medicine_b_id) if row.medicine_b_id else None,
                adverse_event_id=row.adverse_event_id,
                adverse_event_term=aes.get(row.adverse_event_id) if row.adverse_event_id else None,
                interaction_type=row.interaction_type,
                classification=row.classification,
                evidence_text=row.evidence_text,
                review_status=row.review_status,
                is_nlp_candidate=row.is_nlp_candidate,
                limitations=row.limitations,
                provenance=ProvenanceMeta(
                    source_key=src.source_key if src else None,
                    source_name=src.name if src else None,
                    source_version=src.version if src else None,
                    retrieved_at=src.retrieved_at if src else None,
                    limitations=[src.limitations] if src and src.limitations else [],
                ),
            )
        )

    candidates: list[NlpInteractionCandidateOut] = []
    if include_nlp_candidates:
        for ext in interaction_repository.list_nlp_interaction_candidates(
            session,
            medicine_a=medicine_a,
        ):
            candidates.append(
                NlpInteractionCandidateOut(
                    extraction_id=ext.id,
                    relation_type=ext.relation_type,
                    subject_span=ext.subject_span,
                    object_span=ext.object_span,
                    negated=ext.negated,
                    confidence=ext.confidence,
                    review_status=ext.review_status,
                    model_version=f"{ext.model_name}:{ext.model_version}",
                )
            )

    return InteractionSearchResponse(
        curated_interactions=curated,
        total_curated=total,
        page=page,
        page_size=page_size,
        nlp_candidates=candidates,
        safety_caveat=INTERACTION_CAVEAT,
    )


def get_knowledge_graph_subgraph(
    session: Session,
    *,
    center_type: str,
    center_id: UUID,
    include_nlp_candidates: bool,
) -> KnowledgeGraphSubgraph:
    """Build provenance-tagged knowledge graph subgraph centered on Medicine or AdverseEvent."""
    service = KnowledgeGraphQueryService(session)
    try:
        return service.build_subgraph(
            center_type=center_type,
            center_id=center_id,
            include_nlp_candidates=include_nlp_candidates,
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
