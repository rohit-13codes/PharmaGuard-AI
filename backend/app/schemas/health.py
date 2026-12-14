"""Pydantic schemas for health, readiness, metadata, and error envelopes."""

from typing import Any

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Liveness response schema."""

    status: str
    app_name: str
    version: str
    environment: str


class ReadinessCheck(BaseModel):
    """Individual dependency readiness result."""

    configured: bool
    connected: bool
    pgvector_available: bool | None = None
    detail: str


class ReadinessResponse(BaseModel):
    """System readiness response schema."""

    status: str
    app_name: str
    version: str
    database: ReadinessCheck


class PlatformInfoResponse(BaseModel):
    """Basic platform metadata and mandatory research disclaimer."""

    app_name: str
    version: str
    environment: str
    intended_use: str
    safety_disclaimer: str


class ErrorDetail(BaseModel):
    """Structured error body matching PG-DOC-09."""

    code: str
    message: str
    details: dict[str, Any] = {}
    request_id: str | None = None


class ErrorEnvelope(BaseModel):
    """Top-level API error wrapper."""

    error: ErrorDetail
