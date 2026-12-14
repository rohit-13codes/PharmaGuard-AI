"""Medicine search and normalized identity endpoints (/api/v1/medicines/*)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthenticatedPrincipal, get_current_principal
from app.core.database import get_db_session
from app.schemas.common import PaginatedResponse
from app.schemas.medicines import MedicineDetailOut, MedicineListItem
from app.services import medicine_service

router = APIRouter(prefix="/api/v1/medicines", tags=["medicines"])
AnyAuthPrincipal = Annotated[AuthenticatedPrincipal, Depends(get_current_principal)]


@router.get("", response_model=PaginatedResponse[MedicineListItem])
def list_medicines(
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    q: str | None = Query(default=None, description="Search by medicine name or RxCUI"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> PaginatedResponse[MedicineListItem]:
    """Search normalized medicines."""
    return medicine_service.search_medicines(session, query=q, page=page, page_size=page_size)


@router.get("/{medicine_id}", response_model=MedicineDetailOut)
def get_medicine(
    medicine_id: UUID,
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> MedicineDetailOut:
    """Retrieve normalized medicine identity, ingredients, identifiers, and provenance."""
    return medicine_service.get_medicine_by_id(session, medicine_id)
