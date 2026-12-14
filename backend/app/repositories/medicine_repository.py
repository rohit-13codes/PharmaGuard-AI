"""Repository for normalized medicine search and detail lookups."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.provenance import EvidenceSource
from app.models.terminology import DrugIdentifier, DrugIngredient, Medicine


def search_medicines_paginated(
    session: Session,
    *,
    query: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Medicine], int]:
    """Search medicines by preferred name, normalized key, or exact RxCUI."""
    stmt = select(Medicine)
    count_stmt = select(func.count(Medicine.id))

    if query and query.strip():
        cleaned = query.strip()
        pattern = f"%{cleaned.lower()}%"
        filter_clause = or_(
            func.lower(Medicine.preferred_name).like(pattern),
            Medicine.normalized_key.like(pattern),
            Medicine.rxcui == cleaned,
        )
        stmt = stmt.where(filter_clause)
        count_stmt = count_stmt.where(filter_clause)

    total = session.scalar(count_stmt) or 0
    offset = (page - 1) * page_size
    rows = list(
        session.scalars(stmt.order_by(Medicine.preferred_name).offset(offset).limit(page_size))
    )
    return rows, total


def get_medicine_detail(
    session: Session,
    medicine_id: UUID,
) -> tuple[Medicine, list[DrugIngredient], list[DrugIdentifier], EvidenceSource | None] | None:
    """Return medicine with ingredients, external identifiers, and provenance source."""
    med = session.scalar(select(Medicine).where(Medicine.id == medicine_id))
    if med is None:
        return None

    ingredients = list(
        session.scalars(
            select(DrugIngredient)
            .where(DrugIngredient.medicine_id == med.id)
            .order_by(DrugIngredient.ingredient_name)
        )
    )
    identifiers = list(
        session.scalars(
            select(DrugIdentifier)
            .where(DrugIdentifier.medicine_id == med.id)
            .order_by(DrugIdentifier.id_type, DrugIdentifier.id_value)
        )
    )
    source = (
        session.scalar(select(EvidenceSource).where(EvidenceSource.id == med.evidence_source_id))
        if med.evidence_source_id
        else None
    )
    return med, ingredients, identifiers, source
