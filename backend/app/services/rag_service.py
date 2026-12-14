"""RAG document ingestion, ACL enforcement, and citation-grounded query service."""

from __future__ import annotations

import sys
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from rag_engine.chunking.chunker import chunk_document  # noqa: E402
from rag_engine.document_parser.parser import validate_and_parse_document  # noqa: E402
from rag_engine.embeddings.embedder import HashingBiomedicalEmbedder  # noqa: E402
from rag_engine.evaluation.rag_eval import run_curated_rag_evaluation  # noqa: E402
from rag_engine.generation.generator import GroundedAnswerGenerator  # noqa: E402
from rag_engine.reranking.reranker import LexicalPhraseReranker  # noqa: E402
from rag_engine.retrieval.retriever import (  # noqa: E402
    HybridRetriever,
    IndexedChunkCandidate,
)

from app.core.config import Settings  # noqa: E402
from app.models.research import Document, DocumentChunk, Embedding  # noqa: E402
from app.repositories import rag_repository, user_repository  # noqa: E402
from app.schemas.rag import (  # noqa: E402
    RagChunkDetailOut,
    RagCitationOut,
    RagDocumentOut,
    RagEvaluationOut,
    RagQueryRequest,
    RagQueryResponse,
)

_EMBEDDER = HashingBiomedicalEmbedder()
_RETRIEVER = HybridRetriever()
_RERANKER = LexicalPhraseReranker()
_GENERATOR = GroundedAnswerGenerator()


def _resolve_upload_dir(settings: Settings) -> Path:
    raw = Path(settings.upload_storage_dir)
    if not raw.is_absolute():
        raw = (_REPO_ROOT / "backend" / raw).resolve()
    raw.mkdir(parents=True, exist_ok=True)
    return raw


def ingest_authorized_document(
    session: Session,
    *,
    filename: str,
    content_type: str | None,
    payload: bytes,
    title: str | None,
    visibility: str,
    actor_user_id: UUID,
    settings: Settings,
    ip_address: str | None = None,
) -> RagDocumentOut:
    """Validate, parse, chunk, embed, and store an authorized research document."""
    try:
        parsed = validate_and_parse_document(
            filename=filename,
            content_type=content_type,
            payload=payload,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    doc_id = uuid4()
    upload_dir = _resolve_upload_dir(settings) / str(actor_user_id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    dest_path = upload_dir / f"{doc_id}_{parsed.file_name}"
    dest_path.write_bytes(payload)

    doc_row = Document(
        id=doc_id,
        owner_user_id=actor_user_id,
        visibility=visibility,
        title=(title.strip() if title and title.strip() else parsed.file_name),
        file_name=parsed.file_name,
        mime_type=parsed.mime_type,
        file_size_bytes=parsed.size_bytes,
        sha256=parsed.sha256,
        storage_uri=str(dest_path),
        page_count=len(parsed.pages),
        ingestion_status="ready",
    )
    session.add(doc_row)
    session.flush()

    chunks = chunk_document(parsed)
    vectors = _EMBEDDER.embed_texts([c.content_text for c in chunks])
    for chunk, vec in zip(chunks, vectors, strict=True):
        chunk_row = DocumentChunk(
            document_id=doc_row.id,
            chunk_index=chunk.chunk_index,
            page_number=chunk.page_number,
            section_heading=chunk.section_heading,
            content_text=chunk.content_text,
            char_start=chunk.char_start,
            char_end=chunk.char_end,
            token_count=chunk.token_count,
        )
        session.add(chunk_row)
        session.flush()
        session.add(
            Embedding(
                chunk_id=chunk_row.id,
                model_name=_EMBEDDER.model_name,
                model_version=_EMBEDDER.model_version,
                dimensions=_EMBEDDER.dimensions,
                embedding=vec,
            )
        )

    user_repository.create_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="rag.document.uploaded",
        resource_type="document",
        resource_id=str(doc_row.id),
        ip_address=ip_address,
        metadata={
            "file_name": doc_row.file_name,
            "visibility": doc_row.visibility,
            "chunk_count": len(chunks),
        },
    )
    session.commit()
    session.refresh(doc_row)

    return RagDocumentOut(
        id=doc_row.id,
        owner_user_id=doc_row.owner_user_id,
        visibility=doc_row.visibility,
        title=doc_row.title,
        file_name=doc_row.file_name,
        mime_type=doc_row.mime_type,
        file_size_bytes=doc_row.file_size_bytes,
        sha256=doc_row.sha256,
        page_count=doc_row.page_count,
        chunk_count=len(chunks),
        ingestion_status=doc_row.ingestion_status,
        created_at=doc_row.created_at,
    )


def list_documents(
    session: Session,
    *,
    actor_user_id: UUID,
    is_admin: bool,
) -> list[RagDocumentOut]:
    """List documents accessible to actor_user_id."""
    rows = rag_repository.list_accessible_documents(
        session,
        user_id=actor_user_id,
        is_admin=is_admin,
    )
    return [
        RagDocumentOut(
            id=doc.id,
            owner_user_id=doc.owner_user_id,
            visibility=doc.visibility,
            title=doc.title,
            file_name=doc.file_name,
            mime_type=doc.mime_type,
            file_size_bytes=doc.file_size_bytes,
            sha256=doc.sha256,
            page_count=doc.page_count,
            chunk_count=chunk_count,
            ingestion_status=doc.ingestion_status,
            created_at=doc.created_at,
        )
        for doc, chunk_count in rows
    ]


def get_citation_chunk_detail(
    session: Session,
    *,
    doc_id: UUID,
    chunk_id: UUID,
    actor_user_id: UUID,
    is_admin: bool,
) -> RagChunkDetailOut:
    """Resolve exact passage and page text for a citation, enforcing document ACL."""
    doc = rag_repository.get_document_by_id(session, doc_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    if not is_admin and doc.owner_user_id != actor_user_id and doc.visibility == "private":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this private document.",
        )

    found = rag_repository.get_chunk_with_document(session, doc_id=doc_id, chunk_id=chunk_id)
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chunk not found.")
    doc_row, chunk_row = found
    return RagChunkDetailOut(
        document_id=doc_row.id,
        document_title=doc_row.title,
        file_name=doc_row.file_name,
        chunk_id=chunk_row.id,
        chunk_index=chunk_row.chunk_index,
        page_number=chunk_row.page_number,
        section_heading=chunk_row.section_heading,
        content_text=chunk_row.content_text,
    )


def delete_document(
    session: Session,
    *,
    doc_id: UUID,
    actor_user_id: UUID,
    is_admin: bool,
    ip_address: str | None = None,
) -> None:
    """Delete document, chunks, embeddings, and raw upload (owner or admin only)."""
    doc = rag_repository.get_document_by_id(session, doc_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    if not is_admin and doc.owner_user_id != actor_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the document owner or an administrator may delete this document.",
        )

    storage_path = Path(doc.storage_uri)
    chunk_count = session.scalar(
        select(func.count(DocumentChunk.id)).where(DocumentChunk.document_id == doc.id)
    )
    session.delete(doc)
    user_repository.create_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="rag.document.deleted",
        resource_type="document",
        resource_id=str(doc_id),
        ip_address=ip_address,
        metadata={"chunk_count": chunk_count},
    )
    session.commit()
    if storage_path.exists():
        storage_path.unlink(missing_ok=True)


def query_assistant(
    session: Session,
    *,
    payload: RagQueryRequest,
    actor_user_id: UUID,
    is_admin: bool,
    ip_address: str | None = None,
) -> RagQueryResponse:
    """Answer research question grounded strictly in ACL-accessible document chunks."""
    rows = rag_repository.load_accessible_chunk_embeddings(
        session,
        user_id=actor_user_id,
        is_admin=is_admin,
        document_ids=payload.document_ids,
    )
    candidates = [
        IndexedChunkCandidate(
            chunk_id=chunk.id,
            document_id=doc.id,
            document_title=doc.title,
            file_name=doc.file_name,
            page_number=chunk.page_number,
            chunk_index=chunk.chunk_index,
            section_heading=chunk.section_heading,
            content_text=chunk.content_text,
            embedding=list(emb.embedding),
            document_created_at=doc.created_at,
        )
        for doc, chunk, emb in rows
    ]

    q_vec = _EMBEDDER.embed_one(payload.question)
    retrieved = _RETRIEVER.retrieve(
        query=payload.question,
        query_embedding=q_vec,
        candidates=candidates,
        top_k=max(8, payload.top_k * 2),
    )
    reranked = _RERANKER.rerank(
        query=payload.question,
        passages=retrieved,
        top_k=payload.top_k,
    )
    answer = _GENERATOR.generate(
        query=payload.question,
        passages=reranked,
        max_citations=payload.top_k,
    )

    user_repository.create_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="rag.query.executed",
        resource_type="rag_query",
        resource_id=None,
        ip_address=ip_address,
        metadata={
            "abstained": answer.abstained,
            "citation_count": len(answer.citations),
        },
    )
    session.commit()

    return RagQueryResponse(
        question=payload.question,
        answer=answer.answer,
        abstained=answer.abstained,
        citations=[
            RagCitationOut(
                citation_index=c.citation_index,
                document_id=c.document_id,
                document_title=c.document_title,
                file_name=c.file_name,
                chunk_id=c.chunk_id,
                chunk_index=c.chunk_index,
                page_number=c.page_number,
                score=c.score,
                excerpt=c.excerpt,
                document_created_at=c.document_created_at,
            )
            for c in answer.citations
        ],
        disclaimer=answer.disclaimer,
        limitations=answer.limitations,
    )


def get_rag_evaluations() -> RagEvaluationOut:
    """Run and return curated retrieval & groundedness evaluation metrics."""
    summary = run_curated_rag_evaluation()
    return RagEvaluationOut(
        query_count=summary.query_count,
        recall_at_3=summary.recall_at_3,
        mrr=summary.mrr,
        citation_resolution_rate=summary.citation_resolution_rate,
        abstention_accuracy=summary.abstention_accuracy,
        injection_neutralized=summary.injection_neutralized,
    )
