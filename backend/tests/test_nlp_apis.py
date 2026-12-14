"""Integration tests for Biomedical NLP extraction, review, and evaluation endpoints."""

from __future__ import annotations

import sys
from pathlib import Path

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
from app.models import AdverseEvent, Base, Medicine  # noqa: E402
from app.repositories import user_repository  # noqa: E402


def test_nlp_extract_normalize_review_and_evaluations(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'nlp_api.db').as_posix()}"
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
            email="researcher@pharmaguard.test",
            full_name="Researcher",
            password_hash=hash_password("ResearchPass123!"),
            role_names=["researcher"],
        )
        med = Medicine(preferred_name="Ibuprofen", normalized_key="ibuprofen", rxcui="5640")
        ae = AdverseEvent(preferred_term="Gastric Ulcer", normalized_key="gastric ulcer")
        session.add_all([med, ae])
        session.flush()
        med_id = med.id
        ae_id = ae.id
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

    viewer_token = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@pharmaguard.test", "password": "ViewerPass123!"},
    ).json()["access_token"]
    viewer_headers = {"Authorization": f"Bearer {viewer_token}"}

    res_token = client.post(
        "/api/v1/auth/login",
        json={"email": "researcher@pharmaguard.test", "password": "ResearchPass123!"},
    ).json()["access_token"]
    res_headers = {"Authorization": f"Bearer {res_token}"}

    # Viewer cannot extract or review.
    assert (
        client.post(
            "/api/v1/nlp/extract",
            headers=viewer_headers,
            json={"text": "Ibuprofen caused gastric ulcer."},
        ).status_code
        == 403
    )

    extract = client.post(
        "/api/v1/nlp/extract",
        headers=res_headers,
        json={"text": "Ibuprofen caused gastric ulcer in osteoarthritis."},
    )
    assert extract.status_code == 200
    items = extract.json()["extractions"]
    assert len(items) >= 4
    ibu_ent = next(e for e in items if e["entity_type"] == "MEDICINE")
    ulcer_ent = next(e for e in items if e["entity_type"] == "ADVERSE_EVENT")
    assert ibu_ent["normalized_medicine_id"] == str(med_id)
    assert ulcer_ent["normalized_adverse_event_id"] == str(ae_id)
    assert ibu_ent["review_status"] == "candidate"

    # Viewer cannot approve/reject.
    assert (
        client.patch(
            f"/api/v1/nlp/extractions/{ibu_ent['id']}/review",
            headers=viewer_headers,
            json={"review_status": "approved"},
        ).status_code
        == 403
    )

    reviewed = client.patch(
        f"/api/v1/nlp/extractions/{ibu_ent['id']}/review",
        headers=res_headers,
        json={"review_status": "approved"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["review_status"] == "approved"

    listed = client.get("/api/v1/nlp/extractions?review_status=approved", headers=viewer_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    evals = client.get("/api/v1/nlp/evaluations", headers=viewer_headers)
    assert evals.status_code == 200
    assert evals.json()["overall_entity_metrics"]["f1"] >= 0.9
    engine.dispose()
