"""Repository for publications, clinical trials, and user saved queries."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.provenance import EvidenceSource
from app.models.research import ClinicalTrial, Publication, ResearchQuery


def search_publications_paginated(
    session: Session,
    *,
    query: str | None,
    oa_only: bool,
    page: int,
    page_size: int,
) -> tuple[list[tuple[Publication, EvidenceSource | None]], int]:
    """Search publications by title/abstract/PMID/PMCID with optional OA filter."""
    stmt = select(Publication, EvidenceSource).outerjoin(
        EvidenceSource,
        EvidenceSource.id == Publication.evidence_source_id,
    )
    count_stmt = select(func.count(Publication.id))

    if oa_only:
        stmt = stmt.where(Publication.is_open_access.is_(True))
        count_stmt = count_stmt.where(Publication.is_open_access.is_(True))

    if query and query.strip():
        cleaned = query.strip()
        pat = f"%{cleaned.lower()}%"
        cond = or_(
            func.lower(Publication.title).like(pat),
            func.lower(func.coalesce(Publication.abstract, "")).like(pat),
            Publication.pmid == cleaned,
            Publication.pmcid == cleaned.upper(),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = session.scalar(count_stmt) or 0
    offset = (page - 1) * page_size
    rows = list(
        session.execute(
            stmt.order_by(Publication.pub_date.desc(), Publication.title)
            .offset(offset)
            .limit(page_size)
        ).all()
    )
    return [(pub, src) for pub, src in rows], total


def get_publication_by_id(session: Session, publication_id: UUID) -> Publication | None:
    """Fetch a single publication by ID."""
    return session.scalar(select(Publication).where(Publication.id == publication_id))


def search_trials_paginated(
    session: Session,
    *,
    query: str | None,
    status_filter: str | None,
    has_results: bool | None,
    page: int,
    page_size: int,
) -> tuple[list[tuple[ClinicalTrial, EvidenceSource | None]], int]:
    """Search clinical trials by title, NCT ID, status, and posted-results flag."""
    stmt = select(ClinicalTrial, EvidenceSource).outerjoin(
        EvidenceSource,
        EvidenceSource.id == ClinicalTrial.evidence_source_id,
    )
    count_stmt = select(func.count(ClinicalTrial.id))

    if status_filter and status_filter.strip():
        st_upper = status_filter.strip().upper()
        stmt = stmt.where(func.upper(ClinicalTrial.status) == st_upper)
        count_stmt = count_stmt.where(func.upper(ClinicalTrial.status) == st_upper)

    if has_results is not None:
        stmt = stmt.where(ClinicalTrial.has_posted_results.is_(has_results))
        count_stmt = count_stmt.where(ClinicalTrial.has_posted_results.is_(has_results))

    if query and query.strip():
        cleaned = query.strip()
        pat = f"%{cleaned.lower()}%"
        cond = or_(
            func.lower(ClinicalTrial.title).like(pat),
            ClinicalTrial.nct_id == cleaned.upper(),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = session.scalar(count_stmt) or 0
    offset = (page - 1) * page_size
    rows = list(
        session.execute(
            stmt.order_by(ClinicalTrial.start_date.desc(), ClinicalTrial.nct_id)
            .offset(offset)
            .limit(page_size)
        ).all()
    )
    return [(trial, src) for trial, src in rows], total


def create_saved_query(
    session: Session,
    *,
    user_id: UUID,
    query_type: str,
    title: str,
    query_payload: dict[str, Any],
) -> ResearchQuery:
    """Persist a user saved query."""
    row = ResearchQuery(
        user_id=user_id,
        query_type=query_type,
        title=title.strip(),
        query_payload=query_payload,
    )
    session.add(row)
    session.flush()
    return row


def list_saved_queries(session: Session, *, user_id: UUID) -> list[ResearchQuery]:
    """List saved queries owned by user_id."""
    return list(
        session.scalars(
            select(ResearchQuery)
            .where(ResearchQuery.user_id == user_id)
            .order_by(ResearchQuery.created_at.desc())
        )
    )
