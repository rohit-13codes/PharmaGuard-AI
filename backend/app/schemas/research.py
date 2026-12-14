"""Clinical research schemas for publications, trials, citations, and saved queries."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ProvenanceMeta


class PublicationOut(BaseModel):
    """PubMed or PMC OA bibliographic publication record."""

    id: UUID
    record_type: Literal["peer_reviewed_publication"] = "peer_reviewed_publication"
    pmid: str | None
    pmcid: str | None
    doi: str | None
    title: str
    abstract: str | None
    journal: str | None
    pub_date: date | None
    authors: list[str]
    license_info: str | None
    source_url: str
    is_open_access: bool
    provenance: ProvenanceMeta
    evidence_caveat: str


class ClinicalTrialOut(BaseModel):
    """ClinicalTrials.gov study record distinguishing protocol vs posted results."""

    id: UUID
    record_type: Literal["posted_trial_results", "registered_protocol"]
    nct_id: str
    title: str
    status: str
    phase: str | None
    conditions: list[str]
    interventions: list[str]
    has_posted_results: bool
    start_date: date | None
    completion_date: date | None
    source_url: str
    provenance: ProvenanceMeta
    evidence_caveat: str


class CitationOut(BaseModel):
    """Structured citation export for a publication."""

    pmid: str | None
    pmcid: str | None
    doi: str | None
    title: str
    source_url: str
    bibtex: str


class SavedQueryCreateRequest(BaseModel):
    """Payload to save a researcher literature/trial search."""

    query_type: Literal["publications", "trials", "safety"]
    title: str = Field(min_length=1, max_length=255)
    query_payload: dict[str, Any] = Field(default_factory=dict)


class SavedQueryOut(BaseModel):
    """Persisted saved research query."""

    id: UUID
    query_type: str
    title: str
    query_payload: dict[str, Any]
    created_at: datetime
