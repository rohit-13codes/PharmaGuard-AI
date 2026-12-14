"""Medicine search and normalized identity schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import ProvenanceMeta


class DrugIngredientOut(BaseModel):
    """Active ingredient entry."""

    ingredient_name: str
    ingredient_rxcui: str | None
    strength_info: str | None


class DrugIdentifierOut(BaseModel):
    """External cross-walk identifier entry."""

    id_type: str
    id_value: str
    source_name: str


class MedicineListItem(BaseModel):
    """Compact search result item for medicines."""

    id: UUID
    preferred_name: str
    rxcui: str | None
    tty: str | None
    is_generic: bool
    normalized_at: datetime


class MedicineDetailOut(BaseModel):
    """Detailed normalized medicine identity with provenance."""

    id: UUID
    preferred_name: str
    normalized_key: str
    rxcui: str | None
    tty: str | None
    is_generic: bool
    normalized_at: datetime
    ingredients: list[DrugIngredientOut]
    identifiers: list[DrugIdentifierOut]
    provenance: ProvenanceMeta
