"""Dataset catalogue and pipeline run schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class DatasetSummaryOut(BaseModel):
    """Combined catalogue entry and latest ingestion status."""

    source_key: str
    source_name: str
    owner: str
    priority: str
    license_name: str
    official_url: str
    version_or_release_date: str
    ingestion_status: str
    known_limitations: str
    last_retrieved_at: datetime | None = None
    checksum_sha256: str | None = None


class PipelineRunOut(BaseModel):
    """Recorded ETL pipeline execution summary."""

    id: UUID
    evidence_source_id: UUID
    pipeline_name: str
    external_run_id: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    raw_count: int
    processed_count: int
    validated_count: int
    rejected_count: int
    superseded_count: int
    parameters: dict[str, Any]
    error_summary: str | None
