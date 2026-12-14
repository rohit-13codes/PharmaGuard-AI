"""Clinical research API endpoints (/api/v1/research/*)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import AuthenticatedPrincipal, get_current_principal, require_roles
from app.core.database import get_db_session
from app.schemas.common import PaginatedResponse
from app.schemas.research import (
    CitationOut,
    ClinicalTrialOut,
    PublicationOut,
    SavedQueryCreateRequest,
    SavedQueryOut,
)
from app.services import research_service

router = APIRouter(prefix="/api/v1/research", tags=["clinical_research"])
AnyAuthPrincipal = Annotated[AuthenticatedPrincipal, Depends(get_current_principal)]
ResearcherPrincipal = Annotated[
    AuthenticatedPrincipal,
    Depends(require_roles("researcher", "admin")),
]


@router.get("/publications", response_model=PaginatedResponse[PublicationOut])
def list_publications(
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    q: Annotated[str | None, Query(description="Keyword, PMID, or PMCID")] = None,
    oa_only: Annotated[bool, Query()] = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> PaginatedResponse[PublicationOut]:
    """Search PubMed and PMC Open Access publications."""
    return research_service.search_publications(
        session,
        query=q,
        oa_only=oa_only,
        page=page,
        page_size=page_size,
    )


@router.get("/publications/{publication_id}/citation", response_model=CitationOut)
def get_citation(
    publication_id: UUID,
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> CitationOut:
    """Export BibTeX and structured citation metadata for a publication."""
    return research_service.get_publication_citation(session, publication_id)


@router.get("/trials", response_model=PaginatedResponse[ClinicalTrialOut])
def list_trials(
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    q: Annotated[str | None, Query(description="Keyword or NCT ID")] = None,
    trial_status: Annotated[str | None, Query(alias="status")] = None,
    has_results: Annotated[bool | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> PaginatedResponse[ClinicalTrialOut]:
    """Search ClinicalTrials.gov records."""
    return research_service.search_trials(
        session,
        query=q,
        status_filter=trial_status,
        has_results=has_results,
        page=page,
        page_size=page_size,
    )


@router.get("/saved-queries", response_model=list[SavedQueryOut])
def list_saved_queries(
    principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> list[SavedQueryOut]:
    """List saved research queries owned by current user."""
    return research_service.list_user_saved_queries(session, user_id=principal.user.id)


@router.post("/saved-queries", response_model=SavedQueryOut, status_code=status.HTTP_201_CREATED)
def create_saved_query(
    payload: SavedQueryCreateRequest,
    request: Request,
    principal: ResearcherPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> SavedQueryOut:
    """Save a literature, trial, or safety query."""
    client_ip = request.client.host if request.client else "unknown"
    return research_service.save_user_query(
        session,
        payload=payload,
        user_id=principal.user.id,
        ip_address=client_ip,
    )
