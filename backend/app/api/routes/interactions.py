"""Drug Interactions and Knowledge Graph endpoints (/api/v1/interactions, /knowledge-graph)."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from knowledge_graph.entities.models import KnowledgeGraphSubgraph
from sqlalchemy.orm import Session

from app.api.deps import AuthenticatedPrincipal, get_current_principal
from app.core.database import get_db_session
from app.schemas.interactions import InteractionSearchResponse
from app.services import interaction_service

router = APIRouter(prefix="/api/v1", tags=["drug_intelligence"])
AnyAuthPrincipal = Annotated[AuthenticatedPrincipal, Depends(get_current_principal)]


@router.get("/interactions", response_model=InteractionSearchResponse)
def list_interactions(
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    medicine_a: Annotated[UUID | None, Query()] = None,
    medicine_b: Annotated[UUID | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    include_nlp_candidates: Annotated[bool, Query()] = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> InteractionSearchResponse:
    """Search curated drug-interaction and SIDER side-effect evidence."""
    return interaction_service.search_interactions(
        session,
        medicine_a=medicine_a,
        medicine_b=medicine_b,
        query=q,
        include_nlp_candidates=include_nlp_candidates,
        page=page,
        page_size=page_size,
    )


@router.get("/knowledge-graph", response_model=KnowledgeGraphSubgraph)
def get_knowledge_graph(
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    center_type: Annotated[Literal["medicine", "adverse_event"], Query()] = "medicine",
    center_id: Annotated[UUID, Query()] = ...,
    include_nlp_candidates: Annotated[bool, Query()] = False,
) -> KnowledgeGraphSubgraph:
    """Explore provenance-tagged relationships around a Medicine or AdverseEvent."""
    return interaction_service.get_knowledge_graph_subgraph(
        session,
        center_type=center_type,
        center_id=center_id,
        include_nlp_candidates=include_nlp_candidates,
    )
