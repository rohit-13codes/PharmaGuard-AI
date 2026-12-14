"""Biomedical NLP extraction, human review, and evaluation endpoints (/api/v1/nlp/*)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import AuthenticatedPrincipal, get_current_principal, require_roles
from app.core.database import get_db_session
from app.schemas.common import PaginatedResponse
from app.schemas.nlp import (
    NlpEvaluationOut,
    NlpExtractionOut,
    NlpExtractRequest,
    NlpExtractResponse,
    NlpReviewRequest,
)
from app.services import nlp_service

router = APIRouter(prefix="/api/v1/nlp", tags=["biomedical_nlp"])
AnyAuthPrincipal = Annotated[AuthenticatedPrincipal, Depends(get_current_principal)]
ResearcherPrincipal = Annotated[
    AuthenticatedPrincipal,
    Depends(require_roles("researcher", "admin")),
]


@router.post("/extract", response_model=NlpExtractResponse)
def extract_entities_and_relations(
    payload: NlpExtractRequest,
    request: Request,
    principal: ResearcherPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> NlpExtractResponse:
    """Extract candidate biomedical entities and relations for review."""
    client_ip = request.client.host if request.client else "unknown"
    return nlp_service.run_extraction(
        session,
        payload=payload,
        actor_user_id=principal.user.id,
        ip_address=client_ip,
    )


@router.get("/extractions", response_model=PaginatedResponse[NlpExtractionOut])
def list_extractions(
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    review_status: Annotated[str | None, Query()] = None,
    entity_type: Annotated[str | None, Query()] = None,
    publication_id: Annotated[UUID | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> PaginatedResponse[NlpExtractionOut]:
    """List candidate and reviewed biomedical NLP extractions."""
    return nlp_service.list_extractions(
        session,
        page=page,
        page_size=page_size,
        review_status=review_status,
        entity_type=entity_type,
        publication_id=publication_id,
    )


@router.patch("/extractions/{extraction_id}/review", response_model=NlpExtractionOut)
def review_extraction(
    extraction_id: UUID,
    payload: NlpReviewRequest,
    request: Request,
    principal: ResearcherPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> NlpExtractionOut:
    """Approve or reject a candidate NLP extraction."""
    client_ip = request.client.host if request.client else "unknown"
    return nlp_service.review_extraction(
        session,
        extraction_id=extraction_id,
        payload=payload,
        actor_user_id=principal.user.id,
        ip_address=client_ip,
    )


@router.get("/evaluations", response_model=NlpEvaluationOut)
def get_nlp_evaluations(_principal: AnyAuthPrincipal) -> NlpEvaluationOut:
    """Return held-out precision, recall, F1, and error categories by task/model."""
    return nlp_service.get_evaluations()
