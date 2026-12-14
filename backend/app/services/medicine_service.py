"""Medicine search and normalized identity service."""

from __future__ import annotations

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.repositories import medicine_repository
from app.schemas.common import PaginatedResponse, ProvenanceMeta
from app.schemas.medicines import (
    DrugIdentifierOut,
    DrugIngredientOut,
    MedicineDetailOut,
    MedicineListItem,
)


def search_medicines(
    session: Session,
    *,
    query: str | None,
    page: int,
    page_size: int,
) -> PaginatedResponse[MedicineListItem]:
    """Return paginated medicines matching query."""
    rows, total = medicine_repository.search_medicines_paginated(
        session,
        query=query,
        page=page,
        page_size=page_size,
    )
    items = [
        MedicineListItem(
            id=med.id,
            preferred_name=med.preferred_name,
            rxcui=med.rxcui,
            tty=med.tty,
            is_generic=med.is_generic,
            normalized_at=med.normalized_at,
        )
        for med in rows
    ]
    return PaginatedResponse(items=items, page=page, page_size=page_size, total=total)


def get_medicine_by_id(session: Session, medicine_id: UUID) -> MedicineDetailOut:
    """Return normalized medicine identity, ingredients, identifiers, and provenance."""
    detail = medicine_repository.get_medicine_detail(session, medicine_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medicine {medicine_id} was not found.",
        )

    med, ingredients, identifiers, source = detail
    provenance = ProvenanceMeta(
        source_key=source.source_key if source else None,
        source_name=source.name if source else None,
        source_version=source.version if source else None,
        retrieved_at=source.retrieved_at if source else None,
        limitations=[source.limitations] if source and source.limitations else [],
    )
    return MedicineDetailOut(
        id=med.id,
        preferred_name=med.preferred_name,
        normalized_key=med.normalized_key,
        rxcui=med.rxcui,
        tty=med.tty,
        is_generic=med.is_generic,
        normalized_at=med.normalized_at,
        ingredients=[
            DrugIngredientOut(
                ingredient_name=ing.ingredient_name,
                ingredient_rxcui=ing.ingredient_rxcui,
                strength_info=ing.strength_info,
            )
            for ing in ingredients
        ],
        identifiers=[
            DrugIdentifierOut(
                id_type=ident.id_type,
                id_value=ident.id_value,
                source_name=ident.source_name,
            )
            for ident in identifiers
        ],
        provenance=provenance,
    )
