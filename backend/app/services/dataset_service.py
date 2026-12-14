"""Dataset catalogue and pipeline run service."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.repositories import dataset_repository
from app.schemas.common import PaginatedResponse
from app.schemas.datasets import DatasetSummaryOut, PipelineRunOut

DEFAULT_CATALOGUE_PATH = Path(__file__).resolve().parents[3] / "datasets" / "dataset_catalogue.json"


def list_datasets(
    session: Session,
    *,
    catalogue_path: Path = DEFAULT_CATALOGUE_PATH,
) -> list[DatasetSummaryOut]:
    """Merge static catalogue definitions with live DB evidence_sources metadata."""
    db_sources = {src.source_key: src for src in dataset_repository.list_evidence_sources(session)}
    if not catalogue_path.exists():
        return []

    raw = json.loads(catalogue_path.read_text(encoding="utf-8"))
    results: list[DatasetSummaryOut] = []
    for entry in raw.get("entries", []):
        key = entry["source_key"]
        db_src = db_sources.get(key)
        results.append(
            DatasetSummaryOut(
                source_key=key,
                source_name=entry["source_name"],
                owner=entry["owner"],
                priority=entry["priority"],
                license_name=entry["license_name"],
                official_url=entry["official_url"],
                version_or_release_date=db_src.version
                if db_src
                else entry["version_or_release_date"],
                ingestion_status="ingested" if db_src else entry["ingestion_status"],
                known_limitations=entry["known_limitations"],
                last_retrieved_at=db_src.retrieved_at if db_src else None,
                checksum_sha256=db_src.checksum_sha256 if db_src else None,
            )
        )
    return results


def list_pipeline_runs(
    session: Session,
    *,
    page: int,
    page_size: int,
) -> PaginatedResponse[PipelineRunOut]:
    """Return paginated ETL pipeline runs."""
    rows, total = dataset_repository.list_pipeline_runs_paginated(
        session,
        page=page,
        page_size=page_size,
    )
    items = [
        PipelineRunOut(
            id=row.id,
            evidence_source_id=row.evidence_source_id,
            pipeline_name=row.pipeline_name,
            external_run_id=row.external_run_id,
            status=row.status,
            started_at=row.started_at,
            finished_at=row.finished_at,
            raw_count=row.raw_count,
            processed_count=row.processed_count,
            validated_count=row.validated_count,
            rejected_count=row.rejected_count,
            superseded_count=row.superseded_count,
            parameters=row.parameters,
            error_summary=row.error_summary,
        )
        for row in rows
    ]
    return PaginatedResponse(items=items, page=page, page_size=page_size, total=total)
