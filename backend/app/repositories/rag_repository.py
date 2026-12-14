"""ACL-enforced repository for RAG documents, chunks, and embeddings."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.research import Document, DocumentChunk, Embedding


def _accessible_documents_filter(user_id: UUID, is_admin: bool):
    if is_admin:
        return True
    return or_(
        Document.owner_user_id == user_id,
        Document.visibility.in_(["shared", "public"]),
    )


def list_accessible_documents(
    session: Session,
    *,
    user_id: UUID,
    is_admin: bool,
) -> list[tuple[Document, int]]:
    """List documents visible to user_id along with their chunk counts."""
    stmt = select(Document).where(_accessible_documents_filter(user_id, is_admin))
    docs = list(session.scalars(stmt.order_by(Document.created_at.desc())))
    if not docs:
        return []

    doc_ids = [d.id for d in docs]
    counts = dict(
        session.execute(
            select(DocumentChunk.document_id, func.count(DocumentChunk.id))
            .where(DocumentChunk.document_id.in_(doc_ids))
            .group_by(DocumentChunk.document_id)
        ).all()
    )
    return [(d, int(counts.get(d.id, 0))) for d in docs]


def get_accessible_document(
    session: Session,
    *,
    doc_id: UUID,
    user_id: UUID,
    is_admin: bool,
) -> Document | None:
    """Fetch document only if owned by user, shared/public, or admin."""
    stmt = select(Document).where(
        Document.id == doc_id,
        _accessible_documents_filter(user_id, is_admin),
    )
    return session.scalar(stmt)


def get_document_by_id(session: Session, doc_id: UUID) -> Document | None:
    """Fetch document by primary key without ACL filtering (for explicit 403 vs 404 checks)."""
    return session.scalar(select(Document).where(Document.id == doc_id))


def get_chunk_with_document(
    session: Session,
    *,
    doc_id: UUID,
    chunk_id: UUID,
) -> tuple[Document, DocumentChunk] | None:
    """Fetch a single document chunk for citation inspection."""
    row = session.execute(
        select(Document, DocumentChunk)
        .join(DocumentChunk, DocumentChunk.document_id == Document.id)
        .where(Document.id == doc_id, DocumentChunk.id == chunk_id)
    ).first()
    return (row[0], row[1]) if row else None


def load_accessible_chunk_embeddings(
    session: Session,
    *,
    user_id: UUID,
    is_admin: bool,
    document_ids: list[UUID] | None = None,
) -> list[tuple[Document, DocumentChunk, Embedding]]:
    """Load ACL-filtered chunks and embeddings for hybrid retrieval."""
    stmt = (
        select(Document, DocumentChunk, Embedding)
        .join(DocumentChunk, DocumentChunk.document_id == Document.id)
        .join(Embedding, Embedding.chunk_id == DocumentChunk.id)
        .where(_accessible_documents_filter(user_id, is_admin))
    )
    if document_ids:
        stmt = stmt.where(Document.id.in_(document_ids))
    return list(session.execute(stmt).all())
