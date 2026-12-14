"""Health, readiness, and platform info API routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.schemas.health import HealthResponse, PlatformInfoResponse, ReadinessResponse
from app.services.health_service import check_database_readiness

router = APIRouter(tags=["system"])
SettingsDep = Annotated[Settings, Depends(get_settings)]


@router.get("/health", response_model=HealthResponse)
def get_health(settings: SettingsDep) -> HealthResponse:
    """Return process liveness status."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
    )


@router.get("/ready", response_model=ReadinessResponse)
def get_readiness(
    response: Response,
    settings: SettingsDep,
) -> ReadinessResponse:
    """Return service readiness including PostgreSQL and pgvector checks."""
    db_check = check_database_readiness(settings)
    is_ready = db_check.configured and db_check.connected
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(
        status="ready" if is_ready else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        database=db_check,
    )


@router.get("/api/v1/info", response_model=PlatformInfoResponse)
def get_platform_info(settings: SettingsDep) -> PlatformInfoResponse:
    """Return platform identity and mandatory research safety disclaimer."""
    return PlatformInfoResponse(
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        intended_use="Research and analytical pharmaceutical safety decision-support prototype.",
        safety_disclaimer=(
            "Not a medical device, diagnostic system, or prescribing tool. "
            "Spontaneous adverse-event counts do not establish causality or incidence."
        ),
    )
