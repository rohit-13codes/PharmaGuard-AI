"""Reproducible research export endpoints (/api/v1/exports/*)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import AuthenticatedPrincipal, require_roles
from app.core.database import get_db_session
from app.schemas.safety import SafetyExportOut, SafetyExportRequest
from app.services import safety_service

router = APIRouter(prefix="/api/v1/exports", tags=["exports"])
ExportPrincipal = Annotated[
    AuthenticatedPrincipal,
    Depends(require_roles("analyst", "researcher", "admin")),
]


@router.post("/safety-summary", response_model=SafetyExportOut)
def export_safety_summary(
    payload: SafetyExportRequest,
    request: Request,
    principal: ExportPrincipal,
    session: Annotated[Session, Depends(get_db_session)],
) -> SafetyExportOut | Response:
    """Export reproducible safety summary and signals as JSON or CSV with caveats."""
    client_ip = request.client.host if request.client else "unknown"
    export_obj, csv_text = safety_service.build_safety_export(
        session,
        payload=payload,
        actor_user_id=principal.user.id,
        actor_email=principal.user.email,
        ip_address=client_ip,
    )
    if csv_text is not None:
        return Response(
            content=csv_text,
            media_type="text/csv",
            headers={
                "Content-Disposition": 'attachment; filename="pharmaguard_safety_summary.csv"'
            },
        )
    return export_obj
