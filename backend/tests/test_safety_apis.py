"""Integration tests for pharmacovigilance reports, summary, PRR/ROR signals, and exports."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
DATABASE_DIR = REPO_ROOT / "database"
if str(DATABASE_DIR) not in sys.path:
    sys.path.insert(0, str(DATABASE_DIR))

from seeds.seed_roles import seed_roles  # noqa: E402

from app.core.config import Settings, get_settings  # noqa: E402
from app.core.database import get_db_session  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import (  # noqa: E402
    AdverseEvent,
    Base,
    EvidenceSource,
    Medicine,
    PipelineRun,
    SafetyReport,
    SafetyReportDrug,
    SafetyReportOutcome,
    SafetyReportReaction,
)
from app.repositories import user_repository  # noqa: E402


def _setup_safety_test_env(tmp_path: Path):
    db_url = f"sqlite:///{(tmp_path / 'safety_test.db').as_posix()}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with factory() as session:
        seed_roles(session)
        user_repository.create_user(
            session,
            email="viewer@pharmaguard.test",
            full_name="Viewer",
            password_hash=hash_password("ViewerPass123!"),
            role_names=["viewer"],
        )
        user_repository.create_user(
            session,
            email="analyst@pharmaguard.test",
            full_name="Analyst",
            password_hash=hash_password("AnalystPass123!"),
            role_names=["analyst"],
        )

        src = EvidenceSource(
            source_key="openfda",
            name="openFDA Drug Event API",
            owner="FDA",
            official_url="https://open.fda.gov/apis/drug/event/",
            license_name="CC0",
            version="2026-10",
            limitations="Spontaneous reports; no causality.",
        )
        session.add(src)
        session.flush()

        run = PipelineRun(
            evidence_source_id=src.id,
            pipeline_name="openfda_etl",
            external_run_id="openfda_etl_test",
            status="succeeded",
        )
        session.add(run)
        session.flush()

        med_ibu = Medicine(
            preferred_name="Ibuprofen",
            normalized_key="ibuprofen",
            rxcui="5640",
            evidence_source_id=src.id,
        )
        med_other = Medicine(
            preferred_name="Metformin",
            normalized_key="metformin",
            rxcui="6809",
            evidence_source_id=src.id,
        )
        ae_ulcer = AdverseEvent(preferred_term="Gastric Ulcer", normalized_key="gastric ulcer")
        ae_headache = AdverseEvent(preferred_term="Headache", normalized_key="headache")
        session.add_all([med_ibu, med_other, ae_ulcer, ae_headache])
        session.flush()

        # Build 12 deduplicated reports (+1 superseded v1 report that must NOT be double-counted):
        # Ibuprofen + Gastric Ulcer: 4 reports (a=4)
        # Ibuprofen + Headache: 2 reports (b=2)
        # Metformin + Gastric Ulcer: 1 report (c=1)
        # Metformin + Headache: 5 reports (d=5)
        # Total deduplicated N = 12 -> PRR = (4/6)/(1/6) = 4.0; ROR = (4*5)/(2*1) = 10.0
        for idx in range(4):
            rep = SafetyReport(
                evidence_source_id=src.id,
                pipeline_run_id=run.id,
                external_report_id=f"IBU-ULCER-{idx}",
                report_version=1 if idx > 0 else 2,
                is_latest_version=True,
                receive_date=date(2025, 3, 10),
                serious=True,
                country="US",
                raw_payload_ref="page_0001.json",
            )
            session.add(rep)
            session.flush()
            session.add(
                SafetyReportDrug(
                    safety_report_id=rep.id,
                    medicine_id=med_ibu.id,
                    raw_drug_name="Ibuprofen",
                )
            )
            session.add(
                SafetyReportReaction(
                    safety_report_id=rep.id,
                    adverse_event_id=ae_ulcer.id,
                    raw_reaction_term="Gastric Ulcer",
                )
            )
            session.add(
                SafetyReportOutcome(safety_report_id=rep.id, outcome_type="hospitalization")
            )
            if idx == 0:
                v1_id = rep.id
                superseded = SafetyReport(
                    evidence_source_id=src.id,
                    pipeline_run_id=run.id,
                    external_report_id="IBU-ULCER-0",
                    report_version=1,
                    is_latest_version=False,
                    receive_date=date(2025, 2, 1),
                    serious=False,
                    raw_payload_ref="page_0001.json",
                )
                session.add(superseded)
                session.flush()
                session.add(
                    SafetyReportDrug(
                        safety_report_id=superseded.id,
                        medicine_id=med_ibu.id,
                        raw_drug_name="Ibuprofen",
                    )
                )
                session.add(
                    SafetyReportReaction(
                        safety_report_id=superseded.id,
                        adverse_event_id=ae_ulcer.id,
                        raw_reaction_term="Gastric Ulcer",
                    )
                )

        for idx in range(2):
            rep = SafetyReport(
                evidence_source_id=src.id,
                pipeline_run_id=run.id,
                external_report_id=f"IBU-HEAD-{idx}",
                report_version=1,
                is_latest_version=True,
                receive_date=None,
                serious=False,
                country=None,
                raw_payload_ref="page_0001.json",
            )
            session.add(rep)
            session.flush()
            session.add(
                SafetyReportDrug(
                    safety_report_id=rep.id,
                    medicine_id=med_ibu.id,
                    raw_drug_name="Ibuprofen",
                )
            )
            session.add(
                SafetyReportReaction(
                    safety_report_id=rep.id,
                    adverse_event_id=ae_headache.id,
                    raw_reaction_term="Headache",
                )
            )

        rep_met_ulcer = SafetyReport(
            evidence_source_id=src.id,
            pipeline_run_id=run.id,
            external_report_id="MET-ULCER-0",
            report_version=1,
            is_latest_version=True,
            receive_date=date(2025, 4, 1),
            serious=True,
            country="GB",
            raw_payload_ref="page_0001.json",
        )
        session.add(rep_met_ulcer)
        session.flush()
        session.add(
            SafetyReportDrug(
                safety_report_id=rep_met_ulcer.id,
                medicine_id=med_other.id,
                raw_drug_name="Metformin",
            )
        )
        session.add(
            SafetyReportReaction(
                safety_report_id=rep_met_ulcer.id,
                adverse_event_id=ae_ulcer.id,
                raw_reaction_term="Gastric Ulcer",
            )
        )

        for idx in range(5):
            rep = SafetyReport(
                evidence_source_id=src.id,
                pipeline_run_id=run.id,
                external_report_id=f"MET-HEAD-{idx}",
                report_version=1,
                is_latest_version=True,
                receive_date=date(2025, 4, 5),
                serious=False,
                country="US",
                raw_payload_ref="page_0001.json",
            )
            session.add(rep)
            session.flush()
            session.add(
                SafetyReportDrug(
                    safety_report_id=rep.id,
                    medicine_id=med_other.id,
                    raw_drug_name="Metformin",
                )
            )
            session.add(
                SafetyReportReaction(
                    safety_report_id=rep.id,
                    adverse_event_id=ae_headache.id,
                    raw_reaction_term="Headache",
                )
            )

        ibu_id = med_ibu.id
        session.commit()

    settings = Settings(
        app_env="test",
        secret_key="test-secret-key-with-at-least-32-bytes",
        database_url=db_url,
    )
    app = create_app(settings)

    def _override_db():
        s = factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app), engine, ibu_id, v1_id


def test_safety_reports_summary_signals_and_exports(tmp_path: Path) -> None:
    client, engine, ibu_id, sample_report_id = _setup_safety_test_env(tmp_path)

    viewer_token = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@pharmaguard.test", "password": "ViewerPass123!"},
    ).json()["access_token"]
    viewer_headers = {"Authorization": f"Bearer {viewer_token}"}

    analyst_token = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@pharmaguard.test", "password": "AnalystPass123!"},
    ).json()["access_token"]
    analyst_headers = {"Authorization": f"Bearer {analyst_token}"}

    # Deduplicated reports = 12 (the superseded v1 must be excluded).
    reports_resp = client.get("/api/v1/safety/reports", headers=viewer_headers)
    assert reports_resp.status_code == 200
    assert reports_resp.json()["total"] == 12

    filtered = client.get(
        f"/api/v1/safety/reports?medicine_id={ibu_id}&outcome=hospitalization",
        headers=viewer_headers,
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 4

    detail = client.get(f"/api/v1/safety/reports/{sample_report_id}", headers=viewer_headers)
    assert detail.status_code == 200
    assert detail.json()["available_versions"] == [1, 2]
    assert detail.json()["provenance"]["source_key"] == "openfda"

    summary = client.get("/api/v1/safety/summary", headers=viewer_headers)
    assert summary.status_code == 200
    s_json = summary.json()
    assert s_json["denominator_reports"] == 12
    assert s_json["missingness"]["missing_receive_date_count"] == 2
    assert s_json["missingness"]["missing_country_count"] == 2
    assert len(s_json["caveats"]) >= 1

    # Viewer cannot trigger compute or export.
    assert (
        client.post(
            "/api/v1/safety/signals/compute",
            headers=viewer_headers,
            json={"medicine_id": str(ibu_id)},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/exports/safety-summary",
            headers=viewer_headers,
            json={"format": "json"},
        ).status_code
        == 403
    )

    # Analyst triggers PRR & ROR compute.
    compute = client.post(
        "/api/v1/safety/signals/compute",
        headers=analyst_headers,
        json={"medicine_id": str(ibu_id), "metric_types": ["PRR", "ROR"], "min_count": 3},
    )
    assert compute.status_code == 200
    c_json = compute.json()
    assert c_json["denominator_reports"] == 12
    ulcer_prr = next(
        s
        for s in c_json["signals"]
        if s["reaction_term"] == "Gastric Ulcer" and s["metric_type"] == "PRR"
    )
    ulcer_ror = next(
        s
        for s in c_json["signals"]
        if s["reaction_term"] == "Gastric Ulcer" and s["metric_type"] == "ROR"
    )
    assert (
        ulcer_prr["a_count"],
        ulcer_prr["b_count"],
        ulcer_prr["c_count"],
        ulcer_prr["d_count"],
    ) == (
        4,
        2,
        1,
        5,
    )
    assert ulcer_prr["estimate"] == pytest.approx(4.0, abs=1e-6)
    assert ulcer_ror["estimate"] == pytest.approx(10.0, abs=1e-6)

    listed_signals = client.get(
        f"/api/v1/safety/signals?medicine_id={ibu_id}",
        headers=viewer_headers,
    )
    assert listed_signals.status_code == 200
    assert listed_signals.json()["total"] == 4

    # JSON export and CSV export both preserve metadata and caveats.
    json_export = client.post(
        "/api/v1/exports/safety-summary",
        headers=analyst_headers,
        json={"format": "json", "medicine_id": str(ibu_id)},
    )
    assert json_export.status_code == 200
    assert json_export.json()["summary"]["denominator_reports"] == 6

    csv_export = client.post(
        "/api/v1/exports/safety-summary",
        headers=analyst_headers,
        json={"format": "csv", "medicine_id": str(ibu_id)},
    )
    assert csv_export.status_code == 200
    assert "text/csv" in csv_export.headers["content-type"]
    assert "# Caveat:" in csv_export.text
    assert "Gastric Ulcer" in csv_export.text
    engine.dispose()
