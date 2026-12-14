"""Pharmacovigilance reports, descriptive summary, and signal detection routes."""

from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import AuthenticatedPrincipal, get_current_principal, require_roles
from app.core.database import get_db_session
from app.schemas.common import PaginatedResponse
from app.schemas.safety import (
    SafetyReportDetailOut,
    SafetyReportListItem,
    SafetySignalOut,
    SafetySummaryOut,
    SignalComputeRequest,
    SignalComputeResponse,
)
from app.services import safety_service

router = APIRouter(prefix="/api/v1/safety", tags=["pharmacovigilance"])
AnyAuthPrincipal = Annotated[AuthenticatedPrincipal, Depends(get_current_principal)]
ComputePrincipal = Annotated[
    AuthenticatedPrincipal,
    Depends(require_roles("analyst", "researcher", "admin")),
]


@router.get("/reports", response_model=PaginatedResponse[SafetyReportListItem])
def list_reports(
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    medicine_id: Annotated[UUID | None, Query()] = None,
    q: Annotated[str | None, Query(description="Medicine name filter")] = None,
    reaction: Annotated[str | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    serious: Annotated[bool | None, Query()] = None,
    outcome: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> PaginatedResponse[SafetyReportListItem]:
    """Search deduplicated adverse-event reports."""
    return safety_service.list_safety_reports(
        session,
        page=page,
        page_size=page_size,
        medicine_id=medicine_id,
        medicine_query=q,
        reaction=reaction,
        date_from=date_from,
        date_to=date_to,
        serious=serious,
        outcome=outcome,
    )


@router.get("/reports/{report_id}", response_model=SafetyReportDetailOut)
def get_report(
    report_id: UUID,
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> SafetyReportDetailOut:
    """Retrieve full adverse-event report detail with provenance and versions."""
    return safety_service.get_safety_report_detail(session, report_id)


@router.get("/summary", response_model=SafetySummaryOut)
def get_summary(
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    medicine_id: Annotated[UUID | None, Query()] = None,
    reaction: Annotated[str | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    serious: Annotated[bool | None, Query()] = None,
) -> SafetySummaryOut:
    """Return descriptive safety summary with denominators, missingness, and caveats."""
    return safety_service.get_safety_summary(
        session,
        medicine_id=medicine_id,
        reaction=reaction,
        date_from=date_from,
        date_to=date_to,
        serious=serious,
    )


@router.get("/signals", response_model=PaginatedResponse[SafetySignalOut])
def list_signals(
    _principal: AnyAuthPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
    medicine_id: Annotated[UUID | None, Query()] = None,
    metric_type: Annotated[str | None, Query()] = None,
    threshold_met: Annotated[bool | None, Query()] = None,
    analysis_run_id: Annotated[UUID | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> PaginatedResponse[SafetySignalOut]:
    """List computed PRR/ROR statistical signals."""
    return safety_service.list_safety_signals(
        session,
        page=page,
        page_size=page_size,
        medicine_id=medicine_id,
        metric_type=metric_type,
        threshold_met=threshold_met,
        analysis_run_id=analysis_run_id,
    )


@router.post("/signals/compute", response_model=SignalComputeResponse)
def compute_signals(
    payload: SignalComputeRequest,
    request: Request,
    principal: ComputePrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> SignalComputeResponse:
    """Compute and persist PRR/ROR statistical signals over deduplicated reports."""
    client_ip = request.client.host if request.client else "unknown"
    return safety_service.compute_and_store_signals(
        session,
        payload=payload,
        actor_user_id=principal.user.id,
        ip_address=client_ip,
    )
