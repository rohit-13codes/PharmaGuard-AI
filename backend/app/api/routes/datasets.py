"""Dataset catalogue and pipeline run endpoints (/api/v1/datasets/*)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthenticatedPrincipal, get_current_principal
from app.core.database import get_db_session
from app.schemas.common import PaginatedResponse
from app.schemas.datasets import DatasetSummaryOut, PipelineRunOut
from app.services import dataset_service

router = APIRouter(prefix="/api/v1/datasets", tags=["datasets"])
AnyAuthPrincipal = Annotated[AuthenticatedPrincipal, Depends(get_current_principal)]


@router.get("", response_model=list[DatasetSummaryOut])
def get_datasets(
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> list[DatasetSummaryOut]:
    """List dataset catalogue sources merged with ingested provenance."""
    return dataset_service.list_datasets(session)


@router.get("/runs", response_model=PaginatedResponse[PipelineRunOut])
def get_pipeline_runs(
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> PaginatedResponse[PipelineRunOut]:
    """List paginated ETL pipeline execution runs."""
    return dataset_service.list_pipeline_runs(session, page=page, page_size=page_size)
