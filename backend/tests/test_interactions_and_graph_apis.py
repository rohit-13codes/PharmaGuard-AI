"""Integration tests for /api/v1/interactions and /api/v1/knowledge-graph."""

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
from app.models import (  # noqa: E402
    AdverseEvent,
    Base,
    EvidenceSource,
    Interaction,
    Medicine,
    NlpExtraction,
)
from app.repositories import user_repository  # noqa: E402


def test_interactions_keep_nlp_candidates_separate_and_serve_knowledge_graph(
    tmp_path: Path,
) -> None:
    db_url = f"sqlite:///{(tmp_path / 'kg_api.db').as_posix()}"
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
        src = EvidenceSource(
            source_key="sider",
            name="SIDER",
            owner="EMBL",
            official_url="https://sideeffects.embl.de/download/",
            license_name="CC BY-NC-SA",
            version="4.1",
        )
        session.add(src)
        session.flush()

        med_a = Medicine(
            preferred_name="Ibuprofen",
            normalized_key="ibuprofen",
            rxcui="5640",
            evidence_source_id=src.id,
        )
        med_b = Medicine(
            preferred_name="Warfarin",
            normalized_key="warfarin",
            rxcui="11289",
            evidence_source_id=src.id,
        )
        ae = AdverseEvent(preferred_term="Headache", normalized_key="headache")
        session.add_all([med_a, med_b, ae])
        session.flush()

        session.add(
            Interaction(
                evidence_source_id=src.id,
                medicine_a_id=med_a.id,
                medicine_b_id=med_b.id,
                interaction_type="curated_ddi",
                classification="bleeding_risk",
                evidence_text="Curated anticoagulant interaction reference.",
                review_status="curated",
                is_nlp_candidate=False,
            )
        )
        session.add(
            NlpExtraction(
                source_text="Ibuprofen and warfarin were co-mentioned.",
                entity_type="RELATION",
                text_span="Ibuprofen -> warfarin",
                char_start=0,
                char_end=20,
                normalized_medicine_id=med_a.id,
                relation_type="CO_MENTIONED_INTERACTION",
                subject_span="Ibuprofen",
                object_span="warfarin",
                negated=False,
                model_name="baseline",
                model_version="0.1.0",
                confidence=0.68,
                review_status="candidate",
            )
        )
        med_a_id = med_a.id
        med_b_id = med_b.id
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

    token = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@pharmaguard.test", "password": "ViewerPass123!"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    clean = client.get(
        f"/api/v1/interactions?medicine_a={med_a_id}&medicine_b={med_b_id}",
        headers=headers,
    )
    assert clean.status_code == 200
    assert clean.json()["total_curated"] == 1
    assert clean.json()["nlp_candidates"] == []

    with_nlp = client.get(
        f"/api/v1/interactions?medicine_a={med_a_id}&include_nlp_candidates=true",
        headers=headers,
    )
    assert with_nlp.status_code == 200
    assert with_nlp.json()["total_curated"] == 1
    assert len(with_nlp.json()["nlp_candidates"]) == 1

    kg = client.get(
        f"/api/v1/knowledge-graph?center_type=medicine&center_id={med_a_id}",
        headers=headers,
    )
    assert kg.status_code == 200
    assert kg.json()["center_node_id"] == f"Medicine:{med_a_id}"
    assert kg.json()["counts_by_edge_type"]["HAS_DOCUMENTED_INTERACTION"] == 1
    engine.dispose()
