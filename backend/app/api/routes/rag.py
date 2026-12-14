"""AI Research Assistant & RAG endpoints (/api/v1/rag/*)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import AuthenticatedPrincipal, get_current_principal, require_roles
from app.core.config import Settings, get_settings
from app.core.database import get_db_session
from app.schemas.rag import (
    RagChunkDetailOut,
    RagDocumentOut,
    RagEvaluationOut,
    RagQueryRequest,
    RagQueryResponse,
    VisibilityOption,
)
from app.services import rag_service

router = APIRouter(prefix="/api/v1/rag", tags=["ai_research_assistant"])
AnyAuthPrincipal = Annotated[AuthenticatedPrincipal, Depends(get_current_principal)]
QueryPrincipal = Annotated[
    AuthenticatedPrincipal,
    Depends(require_roles("researcher", "analyst", "admin")),
]
UploadPrincipal = Annotated[
    AuthenticatedPrincipal,
    Depends(require_roles("researcher", "admin")),
]


@router.post("/documents", response_model=RagDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    principal: UploadPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    file: Annotated[UploadFile, File(...)],
    title: Annotated[str | None, Form()] = None,
    visibility: Annotated[VisibilityOption, Form()] = "private",
) -> RagDocumentOut:
    """Upload and index an authorized PDF, TXT, or Markdown document."""
    payload = await file.read()
    client_ip = request.client.host if request.client else "unknown"
    return rag_service.ingest_authorized_document(
        session,
        filename=file.filename or "document.txt",
        content_type=file.content_type,
        payload=payload,
        title=title,
        visibility=visibility,
        actor_user_id=principal.user.id,
        settings=settings,
        ip_address=client_ip,
    )


@router.get("/documents", response_model=list[RagDocumentOut])
def list_documents(
    principal: QueryPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> list[RagDocumentOut]:
    """List authorized documents accessible to the authenticated user."""
    is_admin = "admin" in principal.roles
    return rag_service.list_documents(
        session,
        actor_user_id=principal.user.id,
        is_admin=is_admin,
    )


@router.get("/documents/{doc_id}/chunks/{chunk_id}", response_model=RagChunkDetailOut)
def get_citation_passage(
    doc_id: UUID,
    chunk_id: UUID,
    principal: QueryPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> RagChunkDetailOut:
    """Resolve an exact document passage and page number for a citation."""
    is_admin = "admin" in principal.roles
    return rag_service.get_citation_chunk_detail(
        session,
        doc_id=doc_id,
        chunk_id=chunk_id,
        actor_user_id=principal.user.id,
        is_admin=is_admin,
    )


@router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    doc_id: UUID,
    request: Request,
    principal: UploadPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> Response:
    """Delete an uploaded document (owner or admin only)."""
    is_admin = "admin" in principal.roles
    client_ip = request.client.host if request.client else "unknown"
    rag_service.delete_document(
        session,
        doc_id=doc_id,
        actor_user_id=principal.user.id,
        is_admin=is_admin,
        ip_address=client_ip,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/query", response_model=RagQueryResponse)
def query_rag_assistant(
    payload: RagQueryRequest,
    request: Request,
    principal: QueryPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> RagQueryResponse:
    """Answer a research question strictly grounded in accessible documents."""
    is_admin = "admin" in principal.roles
    client_ip = request.client.host if request.client else "unknown"
    return rag_service.query_assistant(
        session,
        payload=payload,
        actor_user_id=principal.user.id,
        is_admin=is_admin,
        ip_address=client_ip,
    )


@router.get("/evaluations", response_model=RagEvaluationOut)
def get_rag_evaluations(_principal: AnyAuthPrincipal) -> RagEvaluationOut:
    """Return RAG retrieval and groundedness evaluation metrics."""
    return rag_service.get_rag_evaluations()
