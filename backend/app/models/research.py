"""Publications, clinical trials, interactions, documents, and RAG vector models."""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import (
    Base,
    JSONType,
    TimestampMixin,
    TSVectorType,
    UUIDPrimaryKeyMixin,
    Vector384Type,
)


class Publication(UUIDPrimaryKeyMixin, Base):
    """PubMed and PMC Open Access bibliographic record."""

    __tablename__ = "publications"

    evidence_source_id: Mapped[UUID] = mapped_column(
        ForeignKey("evidence_sources.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    pmid: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True, index=True)
    pmcid: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True, index=True)
    doi: Mapped[str | None] = mapped_column(String(255), nullable=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    abstract: Mapped[str | None] = mapped_column(Text, nullable=True)
    journal: Mapped[str | None] = mapped_column(String(255), nullable=True)
    pub_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    authors: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    license_info: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    is_open_access: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class ClinicalTrial(UUIDPrimaryKeyMixin, Base):
    """ClinicalTrials.gov registry record."""

    __tablename__ = "clinical_trials"

    evidence_source_id: Mapped[UUID] = mapped_column(
        ForeignKey("evidence_sources.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    nct_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    phase: Mapped[str | None] = mapped_column(String(64), nullable=True)
    conditions: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    interventions: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    has_posted_results: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)


class Interaction(UUIDPrimaryKeyMixin, Base):
    """Documented drug-drug or drug-side-effect relationship (curated vs. NLP candidate)."""

    __tablename__ = "interactions"

    evidence_source_id: Mapped[UUID] = mapped_column(
        ForeignKey("evidence_sources.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    medicine_a_id: Mapped[UUID] = mapped_column(
        ForeignKey("medicines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    medicine_b_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("medicines.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    adverse_event_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("adverse_events.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    interaction_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    classification: Mapped[str] = mapped_column(String(128), nullable=False, default="documented")
    evidence_text: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="curated")
    is_nlp_candidate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    limitations: Mapped[str] = mapped_column(Text, nullable=False, default="")


class Document(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Authorized research document ingested for RAG."""

    __tablename__ = "documents"

    owner_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    evidence_source_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("evidence_sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    visibility: Mapped[str] = mapped_column(String(32), nullable=False, default="private")
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_uri: Mapped[str] = mapped_column(Text, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ingestion_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")


class DocumentChunk(UUIDPrimaryKeyMixin, Base):
    """Page-preserving searchable chunk of an authorized document."""

    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_document_chunk_index"),
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    section_heading: Mapped[str | None] = mapped_column(String(512), nullable=True)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tsv: Mapped[str | None] = mapped_column(TSVectorType, nullable=True)


class Embedding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Versioned vector embedding for a document chunk."""

    __tablename__ = "embeddings"

    chunk_id: Mapped[UUID] = mapped_column(
        ForeignKey("document_chunks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, nullable=False, default=384)
    embedding: Mapped[Any] = mapped_column(Vector384Type, nullable=False)


class ResearchQuery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Saved researcher query or analysis preset."""

    __tablename__ = "research_queries"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    query_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    query_payload: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
