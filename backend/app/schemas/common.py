"""Shared pagination and provenance schemas matching PG-DOC-09."""

from __future__ import annotations

from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated response envelope."""

    items: list[T]
    page: int
    page_size: int
    total: int


class ProvenanceMeta(BaseModel):
    """Source attribution and limitation metadata."""

    source_key: str | None = None
    source_name: str | None = None
    source_version: str | None = None
    retrieved_at: datetime | None = None
    limitations: list[str] = Field(default_factory=list)
