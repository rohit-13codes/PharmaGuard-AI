"""Schemas for authorized RAG document ingestion, citation resolution, and QA."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class RagDocumentOut(BaseModel):
    """Ingested authorized document metadata."""

    id: UUID
    owner_user_id: UUID
    visibility: str
    title: str
    file_name: str
    mime_type: str
    file_size_bytes: int
    sha256: str
    page_count: int
    chunk_count: int
    ingestion_status: str
    created_at: datetime


class RagChunkDetailOut(BaseModel):
    """Exact source passage & page text resolved from a citation."""

    document_id: UUID
    document_title: str
    file_name: str
    chunk_id: UUID
    chunk_index: int
    page_number: int
    section_heading: str | None
    content_text: str


class RagQueryRequest(BaseModel):
    """Research question sent to the AI Research Assistant."""

    question: str = Field(min_length=3, max_length=2000)
    document_ids: list[UUID] | None = None
    top_k: int = Field(default=3, ge=1, le=10)


class RagCitationOut(BaseModel):
    """Verified passage-level citation."""

    citation_index: int
    document_id: UUID
    document_title: str
    file_name: str
    chunk_id: UUID
    chunk_index: int
    page_number: int
    score: float
    excerpt: str
    document_created_at: datetime | None = None


class RagQueryResponse(BaseModel):
    """Grounded RAG answer with citations or abstention flag."""

    question: str
    answer: str
    abstained: bool
    citations: list[RagCitationOut]
    disclaimer: str
    limitations: list[str]


class RagEvaluationOut(BaseModel):
    """Separated retrieval and groundedness evaluation metrics."""

    query_count: int
    recall_at_3: float
    mrr: float
    citation_resolution_rate: float
    abstention_accuracy: float
    injection_neutralized: bool


VisibilityOption = Literal["private", "shared"]
