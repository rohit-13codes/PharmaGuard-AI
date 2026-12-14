"""Drug interaction intelligence schemas keeping curated vs NLP candidates separate."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import ProvenanceMeta


class InteractionOut(BaseModel):
    """Curated drug-drug or drug-side-effect evidence record."""

    id: UUID
    medicine_a_id: UUID
    medicine_a_name: str
    medicine_b_id: UUID | None
    medicine_b_name: str | None
    adverse_event_id: UUID | None
    adverse_event_term: str | None
    interaction_type: str
    classification: str
    evidence_text: str
    review_status: str
    is_nlp_candidate: bool
    limitations: str
    provenance: ProvenanceMeta


class NlpInteractionCandidateOut(BaseModel):
    """Unvalidated NLP-extracted candidate co-mention (kept separate from curated evidence)."""

    extraction_id: UUID
    relation_type: str | None
    subject_span: str | None
    object_span: str | None
    negated: bool
    confidence: float
    review_status: str
    model_version: str


class InteractionSearchResponse(BaseModel):
    """Search response explicitly separating curated references from NLP candidates."""

    curated_interactions: list[InteractionOut]
    total_curated: int
    page: int
    page_size: int
    nlp_candidates: list[NlpInteractionCandidateOut]
    safety_caveat: str
