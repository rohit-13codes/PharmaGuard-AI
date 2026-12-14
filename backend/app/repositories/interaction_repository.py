"""Repository for curated drug interactions and optional NLP candidate separation."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.nlp import NlpExtraction
from app.models.provenance import EvidenceSource
from app.models.research import Interaction
from app.models.terminology import AdverseEvent, Medicine


def search_curated_interactions(
    session: Session,
    *,
    medicine_a: UUID | None,
    medicine_b: UUID | None,
    query: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Interaction], int]:
    """Search strictly non-NLP curated interactions with optional pairwise filter."""
    stmt = select(Interaction).where(Interaction.is_nlp_candidate.is_(False))
    count_stmt = select(func.count(Interaction.id)).where(Interaction.is_nlp_candidate.is_(False))

    if medicine_a is not None and medicine_b is not None:
        pair_filter = or_(
            (Interaction.medicine_a_id == medicine_a) & (Interaction.medicine_b_id == medicine_b),
            (Interaction.medicine_a_id == medicine_b) & (Interaction.medicine_b_id == medicine_a),
        )
        stmt = stmt.where(pair_filter)
        count_stmt = count_stmt.where(pair_filter)
    elif medicine_a is not None:
        single_filter = or_(
            Interaction.medicine_a_id == medicine_a,
            Interaction.medicine_b_id == medicine_a,
        )
        stmt = stmt.where(single_filter)
        count_stmt = count_stmt.where(single_filter)

    if query and query.strip():
        pat = f"%{query.strip().lower()}%"
        med_ids = select(Medicine.id).where(func.lower(Medicine.preferred_name).like(pat))
        ae_ids = select(AdverseEvent.id).where(func.lower(AdverseEvent.preferred_term).like(pat))
        q_filter = or_(
            func.lower(Interaction.evidence_text).like(pat),
            Interaction.medicine_a_id.in_(med_ids),
            Interaction.medicine_b_id.in_(med_ids),
            Interaction.adverse_event_id.in_(ae_ids),
        )
        stmt = stmt.where(q_filter)
        count_stmt = count_stmt.where(q_filter)

    total = session.scalar(count_stmt) or 0
    offset = (page - 1) * page_size
    rows = list(
        session.scalars(
            stmt.order_by(Interaction.classification, Interaction.id)
            .offset(offset)
            .limit(page_size)
        )
    )
    return rows, total


def list_nlp_interaction_candidates(
    session: Session,
    *,
    medicine_a: UUID | None,
    limit: int = 20,
) -> list[NlpExtraction]:
    """Fetch unvalidated NLP relation candidates separately from curated records."""
    stmt = select(NlpExtraction).where(
        NlpExtraction.entity_type == "RELATION",
        NlpExtraction.relation_type.in_(["CO_MENTIONED_INTERACTION", "ASSOCIATED_WITH_EVENT"]),
    )
    if medicine_a is not None:
        stmt = stmt.where(NlpExtraction.normalized_medicine_id == medicine_a)
    return list(session.scalars(stmt.order_by(NlpExtraction.created_at.desc()).limit(limit)))


def load_lookup_maps(
    session: Session,
) -> tuple[dict[UUID, str], dict[UUID, str], dict[UUID, EvidenceSource]]:
    """Load compact lookup dictionaries for rendering interactions."""
    meds = {m.id: m.preferred_name for m in session.scalars(select(Medicine))}
    aes = {a.id: a.preferred_term for a in session.scalars(select(AdverseEvent))}
    sources = {s.id: s for s in session.scalars(select(EvidenceSource))}
    return meds, aes, sources
