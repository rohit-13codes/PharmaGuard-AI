"""Pharmacovigilance reporting, signal computation, and export service."""

from __future__ import annotations

import csv
import io
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from machine_learning.pharmacovigilance.disproportionality import (  # noqa: E402
    SAFETY_SIGNAL_CAVEAT,
    compute_prr,
    compute_ror,
)

from app.models.pharmacovigilance import SafetySignal  # noqa: E402
from app.models.provenance import AnalysisRun, EvidenceSource  # noqa: E402
from app.models.terminology import AdverseEvent, Medicine  # noqa: E402
from app.repositories import safety_repository, user_repository  # noqa: E402
from app.schemas.common import PaginatedResponse, ProvenanceMeta  # noqa: E402
from app.schemas.safety import (  # noqa: E402
    MissingnessSummary,
    MonthlyCountItem,
    ReactionCountItem,
    ReportDrugOut,
    ReportOutcomeOut,
    ReportReactionOut,
    SafetyExportOut,
    SafetyExportRequest,
    SafetyReportDetailOut,
    SafetyReportListItem,
    SafetySignalOut,
    SafetySummaryOut,
    SignalComputeRequest,
    SignalComputeResponse,
)

STANDARD_CAVEATS = [
    SAFETY_SIGNAL_CAVEAT,
    "Spontaneous adverse-event counts are affected by under-reporting, duplicate/follow-up "
    "submissions, stimulated reporting, and missing metadata.",
]


def list_safety_reports(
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
) -> PaginatedResponse[SafetyReportListItem]:
    """List paginated deduplicated safety reports."""
    rows, total = safety_repository.list_reports_paginated(
        session,
        page=page,
        page_size=page_size,
        medicine_id=medicine_id,
        medicine_query=medicine_query,
        reaction=reaction,
        date_from=date_from,
        date_to=date_to,
        serious=serious,
        outcome=outcome,
    )
    items = [
        SafetyReportListItem(
            id=report.id,
            external_report_id=report.external_report_id,
            report_version=report.report_version,
            is_latest_version=report.is_latest_version,
            receive_date=report.receive_date,
            serious=report.serious,
            country=report.country,
            drug_names=drugs,
            reaction_terms=reactions,
            raw_payload_ref=report.raw_payload_ref,
        )
        for report, drugs, reactions in rows
    ]
    return PaginatedResponse(items=items, page=page, page_size=page_size, total=total)


def get_safety_report_detail(session: Session, report_id: UUID) -> SafetyReportDetailOut:
    """Retrieve a full safety report with drugs, reactions, outcomes, and provenance."""
    detail = safety_repository.get_report_detail(session, report_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Safety report {report_id} was not found.",
        )

    report, drugs, reactions, outcomes, versions, source = detail
    provenance = ProvenanceMeta(
        source_key=source.source_key if source else None,
        source_name=source.name if source else None,
        source_version=source.version if source else None,
        retrieved_at=source.retrieved_at if source else None,
        limitations=[source.limitations] if source and source.limitations else [],
    )
    return SafetyReportDetailOut(
        id=report.id,
        external_report_id=report.external_report_id,
        report_version=report.report_version,
        is_latest_version=report.is_latest_version,
        parent_report_id=report.parent_report_id,
        receive_date=report.receive_date,
        receipt_date=report.receipt_date,
        serious=report.serious,
        country=report.country,
        reporter_qualification=report.reporter_qualification,
        raw_payload_ref=report.raw_payload_ref,
        drugs=[
            ReportDrugOut(
                medicine_id=d.medicine_id,
                raw_drug_name=d.raw_drug_name,
                drug_characterization=d.drug_characterization,
                route=d.route,
                indication=d.indication,
                mapping_confidence=d.mapping_confidence,
                mapping_method=d.mapping_method,
            )
            for d in drugs
        ],
        reactions=[
            ReportReactionOut(
                adverse_event_id=r.adverse_event_id,
                raw_reaction_term=r.raw_reaction_term,
                outcome_code=r.outcome_code,
            )
            for r in reactions
        ],
        outcomes=[
            ReportOutcomeOut(outcome_type=o.outcome_type, raw_code=o.raw_code) for o in outcomes
        ],
        available_versions=versions,
        provenance=provenance,
        safety_caveat=SAFETY_SIGNAL_CAVEAT,
    )


def get_safety_summary(
    session: Session,
    *,
    medicine_id: UUID | None = None,
    reaction: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    serious: bool | None = None,
) -> SafetySummaryOut:
    """Build descriptive safety summary with denominators, missingness, and caveats."""
    data = safety_repository.get_descriptive_summary_data(
        session,
        medicine_id=medicine_id,
        reaction=reaction,
        date_from=date_from,
        date_to=date_to,
        serious=serious,
    )
    return SafetySummaryOut(
        denominator_reports=data["denominator_reports"],  # type: ignore[arg-type]
        serious_reports=data["serious_reports"],  # type: ignore[arg-type]
        non_serious_reports=data["non_serious_reports"],  # type: ignore[arg-type]
        missingness=MissingnessSummary(
            missing_receive_date_count=data["missing_receive_date_count"],  # type: ignore[arg-type]
            missing_country_count=data["missing_country_count"],  # type: ignore[arg-type]
            missing_serious_flag_count=data["missing_serious_flag_count"],  # type: ignore[arg-type]
        ),
        top_reactions=[
            ReactionCountItem(adverse_event_id=ae_id, reaction_term=term, report_count=count)
            for ae_id, term, count in data["top_reactions"]  # type: ignore[attr-defined]
        ],
        monthly_trend=[
            MonthlyCountItem(month=m, report_count=cnt)
            for m, cnt in data["monthly_trend"]  # type: ignore[attr-defined]
        ],
        filters_applied={
            "medicine_id": str(medicine_id) if medicine_id else None,
            "reaction": reaction,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
            "serious": serious,
        },
        caveats=list(STANDARD_CAVEATS),
    )


def compute_and_store_signals(
    session: Session,
    *,
    payload: SignalComputeRequest,
    actor_user_id: UUID,
    ip_address: str | None = None,
) -> SignalComputeResponse:
    """Execute reproducible PRR/ROR calculations, persist signals, and log audit event."""
    run = AnalysisRun(
        run_type="prr_ror",
        initiated_by=actor_user_id,
        code_version="0.1.0",
        parameters={
            "medicine_id": str(payload.medicine_id) if payload.medicine_id else None,
            "metric_types": list(payload.metric_types),
            "min_count": payload.min_count,
            "min_ratio": payload.min_ratio,
            "date_from": payload.date_from.isoformat() if payload.date_from else None,
            "date_to": payload.date_to.isoformat() if payload.date_to else None,
        },
        status="running",
    )
    session.add(run)
    session.flush()

    total_reports, contingencies = safety_repository.build_contingency_inputs(
        session,
        medicine_id=payload.medicine_id,
        date_from=payload.date_from,
        date_to=payload.date_to,
    )

    med_names = {m.id: m.preferred_name for m in session.scalars(select(Medicine))}
    ae_terms = {ae.id: ae.preferred_term for ae in session.scalars(select(AdverseEvent))}

    created_out: list[SafetySignalOut] = []
    for (med_id, ae_id), (a, b, c, d) in contingencies.items():
        for metric in payload.metric_types:
            if metric == "PRR":
                res = compute_prr(
                    a=a,
                    b=b,
                    c=c,
                    d=d,
                    min_count=payload.min_count,
                    min_prr=payload.min_ratio,
                )
            else:
                res = compute_ror(
                    a=a,
                    b=b,
                    c=c,
                    d=d,
                    min_count=payload.min_count,
                    min_ror=payload.min_ratio,
                )

            sig = SafetySignal(
                analysis_run_id=run.id,
                medicine_id=med_id,
                adverse_event_id=ae_id,
                metric_type=res.metric_type,
                a_count=res.a_count,
                b_count=res.b_count,
                c_count=res.c_count,
                d_count=res.d_count,
                estimate=res.estimate,
                ci_lower_95=res.ci_lower_95,
                ci_upper_95=res.ci_upper_95,
                threshold_met=res.threshold_met,
                limitations_note=res.limitations_note,
            )
            session.add(sig)
            session.flush()
            created_out.append(
                SafetySignalOut(
                    id=sig.id,
                    analysis_run_id=sig.analysis_run_id,
                    medicine_id=sig.medicine_id,
                    medicine_name=med_names.get(med_id, str(med_id)),
                    adverse_event_id=sig.adverse_event_id,
                    reaction_term=ae_terms.get(ae_id, str(ae_id)),
                    metric_type=sig.metric_type,
                    a_count=sig.a_count,
                    b_count=sig.b_count,
                    c_count=sig.c_count,
                    d_count=sig.d_count,
                    estimate=sig.estimate,
                    ci_lower_95=sig.ci_lower_95,
                    ci_upper_95=sig.ci_upper_95,
                    threshold_met=sig.threshold_met,
                    limitations_note=sig.limitations_note,
                    created_at=sig.created_at,
                )
            )

    run.status = "succeeded"
    run.completed_at = datetime.now(UTC)

    user_repository.create_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="safety.signals.computed",
        resource_type="analysis_run",
        resource_id=str(run.id),
        ip_address=ip_address,
        metadata={
            "denominator_reports": total_reports,
            "signals_created": len(created_out),
        },
    )
    session.commit()

    return SignalComputeResponse(
        analysis_run_id=run.id,
        denominator_reports=total_reports,
        signals_created=len(created_out),
        signals=created_out,
        caveats=list(STANDARD_CAVEATS),
    )


def list_safety_signals(
    session: Session,
    *,
    page: int,
    page_size: int,
    medicine_id: UUID | None = None,
    metric_type: str | None = None,
    threshold_met: bool | None = None,
    analysis_run_id: UUID | None = None,
) -> PaginatedResponse[SafetySignalOut]:
    """List paginated computed safety signals."""
    rows, total = safety_repository.list_signals_paginated(
        session,
        page=page,
        page_size=page_size,
        medicine_id=medicine_id,
        metric_type=metric_type,
        threshold_met=threshold_met,
        analysis_run_id=analysis_run_id,
    )
    items = [
        SafetySignalOut(
            id=sig.id,
            analysis_run_id=sig.analysis_run_id,
            medicine_id=sig.medicine_id,
            medicine_name=med_name,
            adverse_event_id=sig.adverse_event_id,
            reaction_term=ae_term,
            metric_type=sig.metric_type,
            a_count=sig.a_count,
            b_count=sig.b_count,
            c_count=sig.c_count,
            d_count=sig.d_count,
            estimate=sig.estimate,
            ci_lower_95=sig.ci_lower_95,
            ci_upper_95=sig.ci_upper_95,
            threshold_met=sig.threshold_met,
            limitations_note=sig.limitations_note,
            created_at=sig.created_at,
        )
        for sig, med_name, ae_term in rows
    ]
    return PaginatedResponse(items=items, page=page, page_size=page_size, total=total)


def build_safety_export(
    session: Session,
    *,
    payload: SafetyExportRequest,
    actor_user_id: UUID,
    actor_email: str,
    ip_address: str | None = None,
) -> tuple[SafetyExportOut, str | None]:
    """Build reproducible JSON or CSV export with source metadata and caveats."""
    summary = get_safety_summary(
        session,
        medicine_id=payload.medicine_id,
        reaction=payload.reaction,
        date_from=payload.date_from,
        date_to=payload.date_to,
        serious=payload.serious,
    )
    signals_page = list_safety_signals(
        session,
        page=1,
        page_size=100,
        medicine_id=payload.medicine_id,
        analysis_run_id=payload.analysis_run_id,
    )
    sources = [
        ProvenanceMeta(
            source_key=src.source_key,
            source_name=src.name,
            source_version=src.version,
            retrieved_at=src.retrieved_at,
            limitations=[src.limitations] if src.limitations else [],
        )
        for src in session.scalars(select(EvidenceSource).order_by(EvidenceSource.source_key))
    ]
    exported_at = datetime.now(UTC)

    export_obj = SafetyExportOut(
        exported_at=exported_at,
        exported_by_email=actor_email,
        filters_applied=summary.filters_applied,
        sources=sources,
        summary=summary,
        signals=signals_page.items,
        caveats=list(STANDARD_CAVEATS),
    )

    user_repository.create_audit_log(
        session,
        actor_user_id=actor_user_id,
        action="safety.summary.exported",
        resource_type="export",
        resource_id=payload.format,
        ip_address=ip_address,
        metadata={"denominator_reports": summary.denominator_reports},
    )
    session.commit()

    if payload.format == "csv":
        buf = io.StringIO()
        buf.write(f"# PharmaGuard AI Reproducible Safety Export ({exported_at.isoformat()})\n")
        buf.write(f"# Denominator Reports: {summary.denominator_reports}\n")
        buf.write(f"# Caveat: {SAFETY_SIGNAL_CAVEAT}\n")
        writer = csv.writer(buf)
        writer.writerow(
            [
                "medicine_name",
                "reaction_term",
                "metric_type",
                "a_count",
                "b_count",
                "c_count",
                "d_count",
                "estimate",
                "ci_lower_95",
                "ci_upper_95",
                "threshold_met",
                "analysis_run_id",
            ]
        )
        for s in signals_page.items:
            writer.writerow(
                [
                    s.medicine_name,
                    s.reaction_term,
                    s.metric_type,
                    s.a_count,
                    s.b_count,
                    s.c_count,
                    s.d_count,
                    s.estimate,
                    s.ci_lower_95,
                    s.ci_upper_95,
                    s.threshold_met,
                    str(s.analysis_run_id),
                ]
            )
        return export_obj, buf.getvalue()

    return export_obj, None
