"""End-to-end platform journey, security hardening, and performance budget tests."""

from __future__ import annotations

import gzip
import json
import sys
import time
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
DATABASE_DIR = REPO_ROOT / "database"
for p in (REPO_ROOT, DATABASE_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from data_engineering.catalogue import load_dataset_catalogue  # noqa: E402
from data_engineering.pipelines.etl_runner import run_openfda_etl, run_rxnorm_etl  # noqa: E402
from data_engineering.pipelines.sider_etl import run_sider_etl  # noqa: E402
from seeds.seed_roles import seed_roles  # noqa: E402

from app.core.config import Settings, get_settings  # noqa: E402
from app.core.database import get_db_session  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import create_app  # noqa: E402
from app.repositories import user_repository  # noqa: E402

CATALOGUE_PATH = REPO_ROOT / "datasets" / "dataset_catalogue.json"


def test_full_e2e_journey_security_and_performance(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "e2e_platform.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    # 1. Run full Alembic upgrade (0001 -> 0002 -> 0003).
    alembic_cfg = Config(str(DATABASE_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(DATABASE_DIR / "migrations"))
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    # 2. Seed roles + admin + ingest RxNorm, openFDA, and SIDER raw fixtures via ETL.
    catalogue = load_dataset_catalogue(CATALOGUE_PATH)
    rx_dir = tmp_path / "rxnorm"
    rx_dir.mkdir()
    (rx_dir / "001_ibuprofen.json").write_text(
        json.dumps(
            {
                "drugGroup": {
                    "conceptGroup": [
                        {
                            "tty": "IN",
                            "conceptProperties": [
                                {"rxcui": "5640", "name": "Ibuprofen"},
                                {"rxcui": "6809", "name": "Metformin"},
                            ],
                        }
                    ]
                }
            }
        ),
        encoding="utf-8",
    )

    fda_dir = tmp_path / "openfda"
    fda_dir.mkdir()
    reports = []
    for i in range(4):
        reports.append(
            {
                "safetyreportid": f"E2E-IBU-{i}",
                "safetyreportversion": "1",
                "receivedate": "20250301",
                "serious": "1",
                "occurcountry": "US",
                "patient": {
                    "drug": [{"medicinalproduct": "Ibuprofen", "openfda": {"rxcui": ["5640"]}}],
                    "reaction": [{"reactionmeddrapt": "Gastric Ulcer"}],
                },
            }
        )
    for i in range(2):
        reports.append(
            {
                "safetyreportid": f"E2E-IBU-H-{i}",
                "safetyreportversion": "1",
                "receivedate": "20250305",
                "serious": "2",
                "occurcountry": "US",
                "patient": {
                    "drug": [{"medicinalproduct": "Ibuprofen", "openfda": {"rxcui": ["5640"]}}],
                    "reaction": [{"reactionmeddrapt": "Headache"}],
                },
            }
        )
    reports.append(
        {
            "safetyreportid": "E2E-MET-U",
            "safetyreportversion": "1",
            "receivedate": "20250306",
            "serious": "1",
            "occurcountry": "GB",
            "patient": {
                "drug": [{"medicinalproduct": "Metformin", "openfda": {"rxcui": ["6809"]}}],
                "reaction": [{"reactionmeddrapt": "Gastric Ulcer"}],
            },
        }
    )
    for i in range(5):
        reports.append(
            {
                "safetyreportid": f"E2E-MET-H-{i}",
                "safetyreportversion": "1",
                "receivedate": "20250307",
                "serious": "2",
                "occurcountry": "US",
                "patient": {
                    "drug": [{"medicinalproduct": "Metformin", "openfda": {"rxcui": ["6809"]}}],
                    "reaction": [{"reactionmeddrapt": "Headache"}],
                },
            }
        )
    (fda_dir / "page_0001.json").write_text(json.dumps({"results": reports}), encoding="utf-8")

    sider_dir = tmp_path / "sider"
    sider_dir.mkdir()
    (sider_dir / "drug_names.tsv").write_text("CID100003672\tIbuprofen\n", encoding="utf-8")
    with gzip.open(sider_dir / "meddra_all_se.tsv.gz", "wt", encoding="utf-8") as fh:
        fh.write("CID100003672\tCID000003672\tC0038358\tPT\tC0038358\tGastric ulcer\n")

    with factory() as session:
        seed_roles(session)
        user_repository.create_user(
            session,
            email="admin@pharmaguard.test",
            full_name="Admin",
            password_hash=hash_password("AdminPass123!"),
            role_names=["admin"],
        )
        run_rxnorm_etl(
            session,
            entry=catalogue.get_entry("rxnorm"),
            raw_run_dir=rx_dir,
            etl_run_id="e2e_rx_1",
        )
        run_openfda_etl(
            session,
            entry=catalogue.get_entry("openfda"),
            raw_run_dir=fda_dir,
            etl_run_id="e2e_fda_1",
        )
        run_sider_etl(
            session,
            entry=catalogue.get_entry("sider"),
            raw_run_dir=sider_dir,
            etl_run_id="e2e_sider_1",
        )
        session.commit()

    settings = Settings(
        app_env="test",
        secret_key="e2e-secret-key-with-at-least-32-bytes",
        database_url=db_url,
        upload_storage_dir=str(tmp_path / "uploads"),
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
    client = TestClient(app)

    # 3. Admin creates researcher account.
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pharmaguard.test", "password": "AdminPass123!"},
    ).json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    assert (
        client.post(
            "/api/v1/admin/users",
            headers=admin_headers,
            json={
                "email": "res@pharmaguard.test",
                "full_name": "E2E Researcher",
                "password": "ResearchPass123!",
                "roles": ["researcher"],
            },
        ).status_code
        == 201
    )

    res_token = client.post(
        "/api/v1/auth/login",
        json={"email": "res@pharmaguard.test", "password": "ResearchPass123!"},
    ).json()["access_token"]
    res_headers = {"Authorization": f"Bearer {res_token}"}

    # 4. Security checks: tampered JWT & SQLi payloads must be handled safely.
    assert (
        client.get(
            "/api/v1/medicines",
            headers={"Authorization": "Bearer tampered.jwt.token"},
        ).status_code
        == 401
    )
    sqli_resp = client.get(
        "/api/v1/medicines?q=' OR 1=1; DROP TABLE users;--",
        headers=res_headers,
    )
    assert sqli_resp.status_code == 200
    assert sqli_resp.json()["total"] == 0

    # 5. Full Researcher workflow across modules + latency measurements.
    t0 = time.perf_counter()
    med_resp = client.get("/api/v1/medicines?q=Ibuprofen", headers=res_headers)
    ibu_id = med_resp.json()["items"][0]["id"]

    sig_resp = client.post(
        "/api/v1/safety/signals/compute",
        headers=res_headers,
        json={"medicine_id": ibu_id, "metric_types": ["PRR", "ROR"], "min_count": 3},
    )
    assert sig_resp.status_code == 200
    assert sig_resp.json()["denominator_reports"] == 12

    kg_resp = client.get(
        f"/api/v1/knowledge-graph?center_type=medicine&center_id={ibu_id}",
        headers=res_headers,
    )
    assert kg_resp.status_code == 200
    assert kg_resp.json()["counts_by_edge_type"]["HAS_DOCUMENTED_INTERACTION"] >= 1

    nlp_resp = client.post(
        "/api/v1/nlp/extract",
        headers=res_headers,
        json={"text": "Ibuprofen increased gastric ulcer reports in osteoarthritis."},
    )
    assert nlp_resp.status_code == 200

    up_resp = client.post(
        "/api/v1/rag/documents",
        headers=res_headers,
        data={"title": "E2E Study", "visibility": "private"},
        files={
            "file": (
                "e2e.txt",
                b"Ibuprofen carries gastrointestinal ulcer risks in older adults.",
                "text/plain",
            )
        },
    )
    assert up_resp.status_code == 201

    rag_resp = client.post(
        "/api/v1/rag/query",
        headers=res_headers,
        json={"question": "What gastrointestinal risks does ibuprofen carry?"},
    )
    assert rag_resp.status_code == 200
    assert rag_resp.json()["abstained"] is False
    assert len(rag_resp.json()["citations"]) >= 1

    export_resp = client.post(
        "/api/v1/exports/safety-summary",
        headers=res_headers,
        json={"format": "csv", "medicine_id": ibu_id},
    )
    assert export_resp.status_code == 200
    assert "Gastric Ulcer" in export_resp.text

    elapsed = time.perf_counter() - t0
    assert elapsed < 5.0

    # Admin audit logs recorded full activity trail.
    audit = client.get("/api/v1/admin/audit-logs", headers=admin_headers)
    assert audit.status_code == 200
    assert audit.json()["total"] >= 5
    engine.dispose()
