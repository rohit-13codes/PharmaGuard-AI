"""Biomedical NLP extraction, normalization, human review, and evaluation service."""

from __future__ import annotations

import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from machine_learning.evaluation.nlp_eval import evaluate_extractor_on_file  # noqa: E402
from machine_learning.nlp.extractor import (  # noqa: E402
    DEFAULT_ADVERSE_EVENT_TERMS,
    DEFAULT_MEDICINE_TERMS,
    NLP_CANDIDATE_CAVEAT,
    LexiconRuleExtractor,
)

from app.models.nlp import NlpExtraction  # noqa: E402
from app.models.provenance import AnalysisRun  # noqa: E402
from app.models.research import Publication  # noqa: E402
from app.repositories import nlp_repository, user_repository  # noqa: E402
from app.schemas.common import PaginatedResponse  # noqa: E402
from app.schemas.nlp import (  # noqa: E402
    NlpEvaluationOut,
    NlpExtractionOut,
    NlpExtractRequest,
    NlpExtractResponse,
    NlpMetricOut,
    NlpReviewRequest,
)

DEFAULT_EVAL_PATH = _REPO_ROOT / "machine_learning" / "datasets" / "nlp_eval_sample.json"


def _norm_key(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]+", " ", text.lower())).strip()


def _to_extraction_out(row: NlpExtraction) -> NlpExtractionOut:
    return NlpExtractionOut(
        id=row.id,
        analysis_run_id=row.analysis_run_id,
        publication_id=row.publication_id,
        entity_type=row.entity_type,
        text_span=row.text_span,
        char_start=row.char_start,
        char_end=row.char_end,
        normalized_medicine_id=row.normalized_medicine_id,
        normalized_adverse_event_id=row.normalized_adverse_event_id,
        relation_type=row.relation_type,
        subject_span=row.subject_span,
        object_span=row.object_span,
        negated=row.negated,
        model_name=row.model_name,
        model_version=row.model_version,
        confidence=row.confidence,
        review_status=row.review_status,
        reviewed_by=row.reviewed_by,
        reviewed_at=row.reviewed_at,
        created_at=row.created_at,
    )


def run_extraction(
    session: Session,
    *,
    payload: NlpExtractRequest,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> NlpExtractResponse:
    """Run baseline biomedical NER & relation extraction and persist candidate rows."""
    text = payload.text
    if payload.publication_id is not None:
        pub = session.scalar(select(Publication).where(Publication.id == payload.publication_id))
        if pub is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Publication {payload.publication_id} was not found.",
            )
        if not text:
            text = f"{pub.title}. {pub.abstract or ''}".strip()

    if not text or not text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either text or a publication_id with title/abstract is required.",
        )

    med_map, ae_map = nlp_repository.build_normalization_maps(session)
    extractor = LexiconRuleExtractor(
        medicine_terms=sorted(set(DEFAULT_MEDICINE_TERMS) | set(med_map.keys())),
        adverse_event_terms=sorted(set(DEFAULT_ADVERSE_EVENT_TERMS) | set(ae_map.keys())),
    )

    run = AnalysisRun(
        run_type="nlp_ner",
        initiated_by=actor_user_id,
        code_version="0.1.0",
        model_version=f"{extractor.model_name}:{extractor.model_version}",
        parameters={
            "publication_id": str(payload.publication_id) if payload.publication_id else None
        },
        status="running",
    )
    session.add(run)
    session.flush()

    output = extractor.extract(text)
    persisted: list[NlpExtraction] = []

    for ent in output.entities:
        key = _norm_key(ent.text_span)
        row = NlpExtraction(
            analysis_run_id=run.id,
            publication_id=payload.publication_id,
            source_text=text,
            entity_type=ent.entity_type,
            text_span=ent.text_span,
            char_start=ent.char_start,
            char_end=ent.char_end,
            normalized_medicine_id=med_map.get(key) if ent.entity_type == "MEDICINE" else None,
            normalized_adverse_event_id=(
                ae_map.get(key) if ent.entity_type == "ADVERSE_EVENT" else None
            ),
            negated=ent.negated,
            model_name=output.model_name,
            model_version=output.model_version,
            confidence=ent.confidence,
            review_status="candidate",
        )
        session.add(row)
        persisted.append(row)

    for rel in output.relations:
        row = NlpExtraction(
            analysis_run_id=run.id,
            publication_id=payload.publication_id,
            source_text=text,
            entity_type="RELATION",
            text_span=f"{rel.subject_span} -> {rel.object_span}",
            char_start=rel.char_start,
            char_end=rel.char_end,
            normalized_medicine_id=med_map.get(_norm_key(rel.subject_span)),
            normalized_adverse_event_id=(
                ae_map.get(_norm_key(rel.object_span))
                if rel.object_type == "ADVERSE_EVENT"
                else None
            ),
            relation_type=rel.relation_type,
            subject_span=rel.subject_span,
            object_span=rel.object_span,
            negated=rel.negated,
            model_name=output.model_name,
            model_version=output.model_version,
            confidence=rel.confidence,
            review_status="candidate",
        )
        session.add(row)
        persisted.append(row)

    run.status = "succeeded"
    run.completed_at = datetime.now(UTC)
    session.flush()

    user_repository.create_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="nlp.extraction.run",
        resource_type="analysis_run",
        resource_id=str(run.id),
        ip_address=ip_address,
        metadata={"extraction_count": len(persisted)},
    )
    session.commit()

    return NlpExtractResponse(
        analysis_run_id=run.id,
        model_name=output.model_name,
        model_version=output.model_version,
        extractions=[_to_extraction_out(r) for r in persisted],
        caveat=NLP_CANDIDATE_CAVEAT,
    )


def list_extractions(
    session: Session,
    *,
    page: int,
    page_size: int,
    review_status: str | None = None,
    entity_type: str | None = None,
    publication_id: UUID | None = None,
) -> PaginatedResponse[NlpExtractionOut]:
    """List paginated NLP extractions."""
    rows, total = nlp_repository.list_extractions_paginated(
        session,
        page=page,
        page_size=page_size,
        review_status=review_status,
        entity_type=entity_type,
        publication_id=publication_id,
    )
    return PaginatedResponse(
        items=[_to_extraction_out(r) for r in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


def review_extraction(
    session: Session,
    *,
    extraction_id: UUID,
    payload: NlpReviewRequest,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> NlpExtractionOut:
    """Update human-review status (approved/rejected) on a candidate extraction."""
    row = nlp_repository.get_extraction_by_id(session, extraction_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"NLP extraction {extraction_id} was not found.",
        )

    row.review_status = payload.review_status
    row.reviewed_by = actor_user_id
    row.reviewed_at = datetime.now(UTC)

    user_repository.create_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="nlp.extraction.reviewed",
        resource_type="nlp_extraction",
        resource_id=str(row.id),
        ip_address=ip_address,
        metadata={"review_status": payload.review_status},
    )
    session.commit()
    session.refresh(row)
    return _to_extraction_out(row)


def get_evaluations(dataset_path: Path = DEFAULT_EVAL_PATH) -> NlpEvaluationOut:
    """Compute and return evaluated held-out precision/recall/F1 metrics."""
    report = evaluate_extractor_on_file(dataset_path)
    return NlpEvaluationOut(
        dataset_name=report.dataset_name,
        model_name=report.model_name,
        model_version=report.model_version,
        example_count=report.example_count,
        overall_entity_metrics=NlpMetricOut(**report.overall_entity_metrics.__dict__),
        per_entity_metrics=[NlpMetricOut(**m.__dict__) for m in report.per_entity_metrics],
        relation_metrics=NlpMetricOut(**report.relation_metrics.__dict__),
        error_categories=report.error_categories,
        limitations=report.limitations,
    )
