"""Integration tests for /api/v1/datasets and /api/v1/medicines endpoints."""

from __future__ import annotations

import sys
from pathlib import Path
from uuid import uuid4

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
    Base,
    DrugIdentifier,
    DrugIngredient,
    EvidenceSource,
    Medicine,
    PipelineRun,
)
from app.repositories import user_repository  # noqa: E402


def test_datasets_and_medicines_endpoints_require_auth_and_return_provenance(
    tmp_path: Path,
) -> None:
    db_url = f"sqlite:///{(tmp_path / 'core_apis.db').as_posix()}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with factory() as session:
        seed_roles(session)
        user_repository.create_user(
            session,
            email="viewer@pharmaguard.test",
            full_name="Viewer User",
            password_hash=hash_password("ViewerPass123!"),
            role_names=["viewer"],
        )
        src = EvidenceSource(
            source_key="rxnorm",
            name="RxNorm REST API",
            owner="NLM",
            official_url="https://www.nlm.nih.gov/research/umls/rxnorm/",
            license_name="NLM Terms",
            version="2026-12",
            limitations="U.S. clinical drugs.",
        )
        session.add(src)
        session.flush()

        session.add(
            PipelineRun(
                evidence_source_id=src.id,
                pipeline_name="rxnorm_etl",
                external_run_id="rxnorm_etl_seed_1",
                status="succeeded",
                raw_count=1,
                processed_count=1,
                validated_count=1,
            )
        )

        med = Medicine(
            preferred_name="Ibuprofen",
            normalized_key="ibuprofen",
            rxcui="5640",
            tty="IN",
            is_generic=True,
            evidence_source_id=src.id,
        )
        session.add(med)
        session.flush()
        session.add(
            DrugIngredient(
                medicine_id=med.id,
                ingredient_name="Ibuprofen",
                ingredient_rxcui="5640",
            )
        )
        session.add(
            DrugIdentifier(
                medicine_id=med.id,
                id_type="RxCUI",
                id_value="5640",
                source_name="RxNorm",
            )
        )
        med_id = med.id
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
    client = TestClient(app)

    assert client.get("/api/v1/datasets").status_code == 401
    assert client.get("/api/v1/medicines").status_code == 401

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@pharmaguard.test", "password": "ViewerPass123!"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    datasets_resp = client.get("/api/v1/datasets", headers=headers)
    assert datasets_resp.status_code == 200
    rxnorm_entry = next(d for d in datasets_resp.json() if d["source_key"] == "rxnorm")
    assert rxnorm_entry["ingestion_status"] == "ingested"

    runs_resp = client.get("/api/v1/datasets/runs", headers=headers)
    assert runs_resp.status_code == 200
    assert runs_resp.json()["total"] == 1

    med_list = client.get("/api/v1/medicines?q=5640", headers=headers)
    assert med_list.status_code == 200
    assert med_list.json()["total"] == 1
    assert med_list.json()["items"][0]["preferred_name"] == "Ibuprofen"

    med_detail = client.get(f"/api/v1/medicines/{med_id}", headers=headers)
    assert med_detail.status_code == 200
    detail_json = med_detail.json()
    assert detail_json["identifiers"][0]["id_value"] == "5640"
    assert detail_json["provenance"]["source_key"] == "rxnorm"

    not_found = client.get(f"/api/v1/medicines/{uuid4()}", headers=headers)
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "HTTP_404"
    engine.dispose()
