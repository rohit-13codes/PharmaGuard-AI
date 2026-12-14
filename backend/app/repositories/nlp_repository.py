"""Repository queries for biomedical NLP extractions and normalization lookup."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.nlp import NlpExtraction
from app.models.terminology import AdverseEvent, Medicine


def list_extractions_paginated(
    session: Session,
    *,
    page: int,
    page_size: int,
    review_status: str | None = None,
    entity_type: str | None = None,
    publication_id: UUID | None = None,
) -> tuple[list[NlpExtraction], int]:
    """List candidate/reviewed NLP extractions with optional filters."""
    stmt = select(NlpExtraction)
    count_stmt = select(func.count(NlpExtraction.id))

    if review_status:
        stmt = stmt.where(NlpExtraction.review_status == review_status)
        count_stmt = count_stmt.where(NlpExtraction.review_status == review_status)
    if entity_type:
        stmt = stmt.where(NlpExtraction.entity_type == entity_type)
        count_stmt = count_stmt.where(NlpExtraction.entity_type == entity_type)
    if publication_id is not None:
        stmt = stmt.where(NlpExtraction.publication_id == publication_id)
        count_stmt = count_stmt.where(NlpExtraction.publication_id == publication_id)

    total = session.scalar(count_stmt) or 0
    offset = (page - 1) * page_size
    rows = list(
        session.scalars(
            stmt.order_by(NlpExtraction.created_at.desc(), NlpExtraction.char_start)
            .offset(offset)
            .limit(page_size)
        )
    )
    return rows, total


def get_extraction_by_id(session: Session, extraction_id: UUID) -> NlpExtraction | None:
    """Fetch a single NLP extraction by ID."""
    return session.scalar(select(NlpExtraction).where(NlpExtraction.id == extraction_id))


def build_normalization_maps(
    session: Session,
) -> tuple[dict[str, UUID], dict[str, UUID]]:
    """Load normalized_key -> ID maps for medicines and adverse events."""
    med_map = {row.normalized_key: row.id for row in session.scalars(select(Medicine))}
    ae_map = {row.normalized_key: row.id for row in session.scalars(select(AdverseEvent))}
    return med_map, ae_map
