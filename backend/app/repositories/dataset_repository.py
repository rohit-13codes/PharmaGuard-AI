"""Repository for dataset provenance and ETL pipeline run queries."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.provenance import EvidenceSource, PipelineRun


def list_evidence_sources(session: Session) -> list[EvidenceSource]:
    """Return all recorded evidence sources."""
    return list(
        session.scalars(
            select(EvidenceSource).order_by(
                EvidenceSource.source_key, EvidenceSource.created_at.desc()
            )
        )
    )


def list_pipeline_runs_paginated(
    session: Session,
    *,
    page: int,
    page_size: int,
) -> tuple[list[PipelineRun], int]:
    """Return paginated pipeline runs ordered most recent first."""
    total = session.scalar(select(func.count(PipelineRun.id))) or 0
    offset = (page - 1) * page_size
    rows = list(
        session.scalars(
            select(PipelineRun)
            .order_by(PipelineRun.started_at.desc())
            .offset(offset)
            .limit(page_size)
        )
    )
    return rows, total
