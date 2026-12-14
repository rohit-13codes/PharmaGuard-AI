"""Biomedical NLP extraction, review, and evaluation schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class NlpExtractRequest(BaseModel):
    """Input text or publication reference for biomedical NLP extraction."""

    text: str | None = Field(default=None, min_length=5, max_length=20000)
    publication_id: UUID | None = None


class NlpExtractionOut(BaseModel):
    """Persisted candidate entity or relation extraction."""

    id: UUID
    analysis_run_id: UUID | None
    publication_id: UUID | None
    entity_type: str
    text_span: str
    char_start: int
    char_end: int
    normalized_medicine_id: UUID | None
    normalized_adverse_event_id: UUID | None
    relation_type: str | None
    subject_span: str | None
    object_span: str | None
    negated: bool
    model_name: str
    model_version: str
    confidence: float
    review_status: str
    reviewed_by: UUID | None
    reviewed_at: datetime | None
    created_at: datetime


class NlpExtractResponse(BaseModel):
    """Result of running biomedical NLP extraction."""

    analysis_run_id: UUID
    model_name: str
    model_version: str
    extractions: list[NlpExtractionOut]
    caveat: str


class NlpReviewRequest(BaseModel):
    """Human review decision for a candidate NLP extraction."""

    review_status: Literal["approved", "rejected"]


class NlpMetricOut(BaseModel):
    """Precision, recall, and F1 metric block."""

    label: str
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1: float


class NlpEvaluationOut(BaseModel):
    """Evaluated NLP model performance and error taxonomy."""

    dataset_name: str
    model_name: str
    model_version: str
    example_count: int
    overall_entity_metrics: NlpMetricOut
    per_entity_metrics: list[NlpMetricOut]
    relation_metrics: NlpMetricOut
    error_categories: dict[str, int]
    limitations: list[str]
