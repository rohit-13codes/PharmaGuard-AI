"""Clinical research service enforcing source traceability and evidence caveats."""

from __future__ import annotations

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.repositories import research_repository, user_repository
from app.schemas.common import PaginatedResponse, ProvenanceMeta
from app.schemas.research import (
    CitationOut,
    ClinicalTrialOut,
    PublicationOut,
    SavedQueryCreateRequest,
    SavedQueryOut,
)

CLINICAL_EVIDENCE_CAVEAT = (
    "A registered trial is not necessarily completed or positive; "
    "abstracts and registry summaries are not substitutes for full critical appraisal."
)


def _source_provenance(src) -> ProvenanceMeta:
    if src is None:
        return ProvenanceMeta(limitations=[CLINICAL_EVIDENCE_CAVEAT])
    return ProvenanceMeta(
        source_key=src.source_key,
        source_name=src.name,
        source_version=src.version,
        retrieved_at=src.retrieved_at,
        limitations=[src.limitations] if src.limitations else [CLINICAL_EVIDENCE_CAVEAT],
    )


def search_publications(
    session: Session,
    *,
    query: str | None,
    oa_only: bool,
    page: int,
    page_size: int,
) -> PaginatedResponse[PublicationOut]:
    """Search publications with provenance and evidence caveats."""
    rows, total = research_repository.search_publications_paginated(
        session,
        query=query,
        oa_only=oa_only,
        page=page,
        page_size=page_size,
    )
    items = [
        PublicationOut(
            id=pub.id,
            pmid=pub.pmid,
            pmcid=pub.pmcid,
            doi=pub.doi,
            title=pub.title,
            abstract=pub.abstract,
            journal=pub.journal,
            pub_date=pub.pub_date,
            authors=pub.authors,
            license_info=pub.license_info,
            source_url=pub.source_url,
            is_open_access=pub.is_open_access,
            provenance=_source_provenance(src),
            evidence_caveat=CLINICAL_EVIDENCE_CAVEAT,
        )
        for pub, src in rows
    ]
    return PaginatedResponse(items=items, page=page, page_size=page_size, total=total)


def get_publication_citation(session: Session, publication_id: UUID) -> CitationOut:
    """Build BibTeX and structured citation metadata for a publication."""
    pub = research_repository.get_publication_by_id(session, publication_id)
    if pub is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Publication {publication_id} was not found.",
        )

    cite_key = f"pmid_{pub.pmid}" if pub.pmid else f"pub_{str(pub.id)[:8]}"
    authors_str = " and ".join(pub.authors) if pub.authors else "Unknown"
    year_str = str(pub.pub_date.year) if pub.pub_date else "n.d."
    bibtex = (
        f"@article{{{cite_key},\n"
        f"  title = {{{pub.title}}},\n"
        f"  author = {{{authors_str}}},\n"
        f"  journal = {{{pub.journal or 'Unknown'}}},\n"
        f"  year = {{{year_str}}},\n"
        f"  url = {{{pub.source_url}}}\n"
        f"}}"
    )
    return CitationOut(
        pmid=pub.pmid,
        pmcid=pub.pmcid,
        doi=pub.doi,
        title=pub.title,
        source_url=pub.source_url,
        bibtex=bibtex,
    )


def search_trials(
    session: Session,
    *,
    query: str | None,
    status_filter: str | None,
    has_results: bool | None,
    page: int,
    page_size: int,
) -> PaginatedResponse[ClinicalTrialOut]:
    """Search clinical trials, distinguishing protocols from posted results."""
    rows, total = research_repository.search_trials_paginated(
        session,
        query=query,
        status_filter=status_filter,
        has_results=has_results,
        page=page,
        page_size=page_size,
    )
    items = [
        ClinicalTrialOut(
            id=trial.id,
            record_type=(
                "posted_trial_results" if trial.has_posted_results else "registered_protocol"
            ),
            nct_id=trial.nct_id,
            title=trial.title,
            status=trial.status,
            phase=trial.phase,
            conditions=trial.conditions,
            interventions=trial.interventions,
            has_posted_results=trial.has_posted_results,
            start_date=trial.start_date,
            completion_date=trial.completion_date,
            source_url=trial.source_url,
            provenance=_source_provenance(src),
            evidence_caveat=CLINICAL_EVIDENCE_CAVEAT,
        )
        for trial, src in rows
    ]
    return PaginatedResponse(items=items, page=page, page_size=page_size, total=total)


def save_user_query(
    session: Session,
    *,
    payload: SavedQueryCreateRequest,
    user_id: UUID,
    ip_address: str | None = None,
) -> SavedQueryOut:
    """Create a saved query for a researcher or admin."""
    row = research_repository.create_saved_query(
        session,
        user_id=user_id,
        query_type=payload.query_type,
        title=payload.title,
        query_payload=payload.query_payload,
    )
    user_repository.create_audit_log(
        session,
        actor_user_id=user_id,
        action="research.query.saved",
        resource_type="research_query",
        resource_id=str(row.id),
        ip_address=ip_address,
        metadata={"query_type": row.query_type},
    )
    session.commit()
    return SavedQueryOut(
        id=row.id,
        query_type=row.query_type,
        title=row.title,
        query_payload=row.query_payload,
        created_at=row.created_at,
    )


def list_user_saved_queries(session: Session, *, user_id: UUID) -> list[SavedQueryOut]:
    """List saved queries for the current authenticated user."""
    rows = research_repository.list_saved_queries(session, user_id=user_id)
    return [
        SavedQueryOut(
            id=row.id,
            query_type=row.query_type,
            title=row.title,
            query_payload=row.query_payload,
            created_at=row.created_at,
        )
        for row in rows
    ]
