"""Repository queries for deduplicated safety reports, summaries, and signals."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from uuid import UUID

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models.pharmacovigilance import (
    SafetyReport,
    SafetyReportDrug,
    SafetyReportOutcome,
    SafetyReportReaction,
    SafetySignal,
)
from app.models.provenance import EvidenceSource
from app.models.terminology import AdverseEvent, Medicine


def _apply_report_filters(
    stmt: Select,
    *,
    medicine_id: UUID | None = None,
    medicine_query: str | None = None,
    reaction: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    serious: bool | None = None,
    outcome: str | None = None,
    latest_only: bool = True,
) -> Select:
    if latest_only:
        stmt = stmt.where(SafetyReport.is_latest_version.is_(True))
    if date_from is not None:
        stmt = stmt.where(SafetyReport.receive_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(SafetyReport.receive_date <= date_to)
    if serious is not None:
        stmt = stmt.where(SafetyReport.serious.is_(serious))

    if medicine_id is not None:
        sub = select(SafetyReportDrug.safety_report_id).where(
            SafetyReportDrug.medicine_id == medicine_id
        )
        stmt = stmt.where(SafetyReport.id.in_(sub))
    elif medicine_query and medicine_query.strip():
        pat = f"%{medicine_query.strip().lower()}%"
        sub = (
            select(SafetyReportDrug.safety_report_id)
            .outerjoin(Medicine, Medicine.id == SafetyReportDrug.medicine_id)
            .where(
                or_(
                    func.lower(SafetyReportDrug.raw_drug_name).like(pat),
                    func.lower(Medicine.preferred_name).like(pat),
                )
            )
        )
        stmt = stmt.where(SafetyReport.id.in_(sub))

    if reaction and reaction.strip():
        r_pat = f"%{reaction.strip().lower()}%"
        sub = select(SafetyReportReaction.safety_report_id).where(
            func.lower(SafetyReportReaction.raw_reaction_term).like(r_pat)
        )
        stmt = stmt.where(SafetyReport.id.in_(sub))

    if outcome and outcome.strip():
        sub = select(SafetyReportOutcome.safety_report_id).where(
            func.lower(SafetyReportOutcome.outcome_type) == outcome.strip().lower()
        )
        stmt = stmt.where(SafetyReport.id.in_(sub))

    return stmt


def list_reports_paginated(
    session: Session,
    *,
    page: int,
    page_size: int,
    medicine_id: UUID | None = None,
    medicine_query: str | None = None,
    reaction: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    serious: bool | None = None,
    outcome: str | None = None,
    latest_only: bool = True,
) -> tuple[list[tuple[SafetyReport, list[str], list[str]]], int]:
    """List paginated deduplicated safety reports with linked drug/reaction names."""
    base = _apply_report_filters(
        select(SafetyReport),
        medicine_id=medicine_id,
        medicine_query=medicine_query,
        reaction=reaction,
        date_from=date_from,
        date_to=date_to,
        serious=serious,
        outcome=outcome,
        latest_only=latest_only,
    )
    count_stmt = select(func.count()).select_from(base.subquery())
    total = session.scalar(count_stmt) or 0

    offset = (page - 1) * page_size
    reports = list(
        session.scalars(
            base.order_by(SafetyReport.receive_date.desc(), SafetyReport.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
    )
    if not reports:
        return [], total

    report_ids = [r.id for r in reports]
    drugs_map: dict[UUID, list[str]] = defaultdict(list)
    for rid, raw_name in session.execute(
        select(SafetyReportDrug.safety_report_id, SafetyReportDrug.raw_drug_name).where(
            SafetyReportDrug.safety_report_id.in_(report_ids)
        )
    ):
        drugs_map[rid].append(raw_name)

    reactions_map: dict[UUID, list[str]] = defaultdict(list)
    for rid, raw_term in session.execute(
        select(
            SafetyReportReaction.safety_report_id,
            SafetyReportReaction.raw_reaction_term,
        ).where(SafetyReportReaction.safety_report_id.in_(report_ids))
    ):
        reactions_map[rid].append(raw_term)

    items = [(r, drugs_map[r.id], reactions_map[r.id]) for r in reports]
    return items, total


def get_report_detail(
    session: Session,
    report_id: UUID,
) -> (
    tuple[
        SafetyReport,
        list[SafetyReportDrug],
        list[SafetyReportReaction],
        list[SafetyReportOutcome],
        list[int],
        EvidenceSource | None,
    ]
    | None
):
    """Fetch a single report with all child records, version list, and provenance."""
    report = session.scalar(select(SafetyReport).where(SafetyReport.id == report_id))
    if report is None:
        return None

    drugs = list(
        session.scalars(
            select(SafetyReportDrug).where(SafetyReportDrug.safety_report_id == report.id)
        )
    )
    reactions = list(
        session.scalars(
            select(SafetyReportReaction).where(SafetyReportReaction.safety_report_id == report.id)
        )
    )
    outcomes = list(
        session.scalars(
            select(SafetyReportOutcome).where(SafetyReportOutcome.safety_report_id == report.id)
        )
    )
    versions = list(
        session.scalars(
            select(SafetyReport.report_version)
            .where(
                SafetyReport.evidence_source_id == report.evidence_source_id,
                SafetyReport.external_report_id == report.external_report_id,
            )
            .order_by(SafetyReport.report_version)
        )
    )
    source = session.scalar(
        select(EvidenceSource).where(EvidenceSource.id == report.evidence_source_id)
    )
    return report, drugs, reactions, outcomes, versions, source


def get_descriptive_summary_data(
    session: Session,
    *,
    medicine_id: UUID | None = None,
    reaction: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    serious: bool | None = None,
) -> dict[str, object]:
    """Compute descriptive statistics over deduplicated latest reports."""
    stmt = _apply_report_filters(
        select(SafetyReport),
        medicine_id=medicine_id,
        reaction=reaction,
        date_from=date_from,
        date_to=date_to,
        serious=serious,
        latest_only=True,
    )
    reports = list(session.scalars(stmt))
    report_ids = [r.id for r in reports]

    serious_count = sum(1 for r in reports if r.serious is True)
    non_serious_count = sum(1 for r in reports if r.serious is False)
    missing_serious = sum(1 for r in reports if r.serious is None)
    missing_date = sum(1 for r in reports if r.receive_date is None)
    missing_country = sum(1 for r in reports if not r.country)

    month_counts: Counter[str] = Counter()
    for r in reports:
        if r.receive_date is not None:
            month_counts[r.receive_date.strftime("%Y-%m")] += 1

    reaction_counts: list[tuple[UUID | None, str, int]] = []
    if report_ids:
        seen_per_report: set[tuple[UUID, UUID | None, str]] = set()
        term_counter: Counter[tuple[UUID | None, str]] = Counter()
        for rid, ae_id, term in session.execute(
            select(
                SafetyReportReaction.safety_report_id,
                SafetyReportReaction.adverse_event_id,
                SafetyReportReaction.raw_reaction_term,
            ).where(SafetyReportReaction.safety_report_id.in_(report_ids))
        ):
            key = (rid, ae_id, term)
            if key not in seen_per_report:
                seen_per_report.add(key)
                term_counter[(ae_id, term)] += 1
        reaction_counts = [
            (ae_id, term, count) for (ae_id, term), count in term_counter.most_common(15)
        ]

    return {
        "denominator_reports": len(reports),
        "serious_reports": serious_count,
        "non_serious_reports": non_serious_count,
        "missing_receive_date_count": missing_date,
        "missing_country_count": missing_country,
        "missing_serious_flag_count": missing_serious,
        "top_reactions": reaction_counts,
        "monthly_trend": sorted(month_counts.items()),
    }


def build_contingency_inputs(
    session: Session,
    *,
    medicine_id: UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> tuple[int, dict[tuple[UUID, UUID], tuple[int, int, int, int]]]:
    """Build exact 2x2 (a, b, c, d) counts over deduplicated reports in the window."""
    stmt = _apply_report_filters(
        select(SafetyReport.id),
        date_from=date_from,
        date_to=date_to,
        latest_only=True,
    )
    report_ids = list(session.scalars(stmt))
    total_reports = len(report_ids)
    if total_reports == 0:
        return 0, {}

    med_reports: dict[UUID, set[UUID]] = defaultdict(set)
    for rid, mid in session.execute(
        select(SafetyReportDrug.safety_report_id, SafetyReportDrug.medicine_id).where(
            SafetyReportDrug.safety_report_id.in_(report_ids),
            SafetyReportDrug.medicine_id.is_not(None),
        )
    ):
        if mid is not None:
            med_reports[mid].add(rid)

    ae_reports: dict[UUID, set[UUID]] = defaultdict(set)
    for rid, ae_id in session.execute(
        select(
            SafetyReportReaction.safety_report_id,
            SafetyReportReaction.adverse_event_id,
        ).where(
            SafetyReportReaction.safety_report_id.in_(report_ids),
            SafetyReportReaction.adverse_event_id.is_not(None),
        )
    ):
        if ae_id is not None:
            ae_reports[ae_id].add(rid)

    target_meds = (
        [medicine_id]
        if medicine_id is not None and medicine_id in med_reports
        else list(med_reports)
    )
    if medicine_id is not None and medicine_id not in med_reports:
        return total_reports, {}

    contingencies: dict[tuple[UUID, UUID], tuple[int, int, int, int]] = {}
    for mid in target_meds:
        m_set = med_reports[mid]
        for ae_id, e_set in ae_reports.items():
            a = len(m_set & e_set)
            if a == 0:
                continue
            b = len(m_set) - a
            c = len(e_set) - a
            d = total_reports - (a + b + c)
            contingencies[(mid, ae_id)] = (a, b, c, d)

    return total_reports, contingencies


def list_signals_paginated(
    session: Session,
    *,
    page: int,
    page_size: int,
    medicine_id: UUID | None = None,
    metric_type: str | None = None,
    threshold_met: bool | None = None,
    analysis_run_id: UUID | None = None,
) -> tuple[list[tuple[SafetySignal, str, str]], int]:
    """List computed safety signals joined with normalized medicine and reaction names."""
    stmt = (
        select(SafetySignal, Medicine.preferred_name, AdverseEvent.preferred_term)
        .join(Medicine, Medicine.id == SafetySignal.medicine_id)
        .join(AdverseEvent, AdverseEvent.id == SafetySignal.adverse_event_id)
    )
    count_stmt = select(func.count(SafetySignal.id))

    if medicine_id is not None:
        stmt = stmt.where(SafetySignal.medicine_id == medicine_id)
        count_stmt = count_stmt.where(SafetySignal.medicine_id == medicine_id)
    if metric_type:
        stmt = stmt.where(SafetySignal.metric_type == metric_type.upper())
        count_stmt = count_stmt.where(SafetySignal.metric_type == metric_type.upper())
    if threshold_met is not None:
        stmt = stmt.where(SafetySignal.threshold_met.is_(threshold_met))
        count_stmt = count_stmt.where(SafetySignal.threshold_met.is_(threshold_met))
    if analysis_run_id is not None:
        stmt = stmt.where(SafetySignal.analysis_run_id == analysis_run_id)
        count_stmt = count_stmt.where(SafetySignal.analysis_run_id == analysis_run_id)

    total = session.scalar(count_stmt) or 0
    offset = (page - 1) * page_size
    rows = list(
        session.execute(
            stmt.order_by(SafetySignal.created_at.desc(), SafetySignal.a_count.desc())
            .offset(offset)
            .limit(page_size)
        ).all()
    )
    return [(sig, med_name, ae_term) for sig, med_name, ae_term in rows], total
