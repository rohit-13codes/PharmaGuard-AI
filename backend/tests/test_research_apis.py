"""Integration tests for Clinical Research API endpoints (/api/v1/research/*)."""

from __future__ import annotations

import sys
from datetime import date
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
from app.models import Base, ClinicalTrial, EvidenceSource, Publication  # noqa: E402
from app.repositories import user_repository  # noqa: E402


def test_publications_trials_citations_and_saved_queries(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'research_api.db').as_posix()}"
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

        pm_src = EvidenceSource(
            source_key="pubmed",
            name="PubMed",
            owner="NCBI",
            official_url="https://pubmed.ncbi.nlm.nih.gov/",
            license_name="NLM Guidelines",
            version="2026-12",
            limitations="Abstracts do not replace full-text appraisal.",
        )
        ct_src = EvidenceSource(
            source_key="clinicaltrials",
            name="ClinicalTrials.gov",
            owner="NLM",
            official_url="https://clinicaltrials.gov/data-api",
            license_name="CT.gov Terms",
            version="v2",
            limitations="Protocols do not imply completion.",
        )
        session.add_all([pm_src, ct_src])
        session.flush()

        pub_oa = Publication(
            evidence_source_id=pm_src.id,
            pmid="39000111",
            pmcid="PMC1001",
            doi="10.1000/pg.1",
            title="Ibuprofen Gastrointestinal Risk Review",
            abstract="Systematic evaluation of NSAID reports.",
            journal="Drug Safety Journal",
            pub_date=date(2025, 2, 10),
            authors=["A Rao", "B Patel"],
            license_info="CC BY",
            source_url="https://pubmed.ncbi.nlm.nih.gov/39000111/",
            is_open_access=True,
        )
        pub_closed = Publication(
            evidence_source_id=pm_src.id,
            pmid="39000222",
            title="Metformin Long-Term Study",
            abstract="Observational cohort summary.",
            journal="Clinical Pharmacology",
            pub_date=date(2024, 11, 1),
            authors=["C Nair"],
            source_url="https://pubmed.ncbi.nlm.nih.gov/39000222/",
            is_open_access=False,
        )
        trial_results = ClinicalTrial(
            evidence_source_id=ct_src.id,
            nct_id="NCT01234567",
            title="Ibuprofen Phase 3 Comparative Safety Trial",
            status="COMPLETED",
            phase="PHASE3",
            conditions=["Osteoarthritis"],
            interventions=["Ibuprofen"],
            has_posted_results=True,
            start_date=date(2023, 1, 1),
            source_url="https://clinicaltrials.gov/study/NCT01234567",
        )
        trial_proto = ClinicalTrial(
            evidence_source_id=ct_src.id,
            nct_id="NCT07654321",
            title="Metformin Prospective Safety Protocol",
            status="RECRUITING",
            phase="PHASE2",
            conditions=["Type 2 Diabetes"],
            interventions=["Metformin"],
            has_posted_results=False,
            start_date=date(2025, 1, 1),
            source_url="https://clinicaltrials.gov/study/NCT07654321",
        )
        session.add_all([pub_oa, pub_closed, trial_results, trial_proto])
        session.flush()
        pub_oa_id = pub_oa.id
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

    pubs = client.get("/api/v1/research/publications?oa_only=true", headers=viewer_headers)
    assert pubs.status_code == 200
    assert pubs.json()["total"] == 1
    assert pubs.json()["items"][0]["record_type"] == "peer_reviewed_publication"
    assert pubs.json()["items"][0]["provenance"]["source_key"] == "pubmed"

    cite = client.get(
        f"/api/v1/research/publications/{pub_oa_id}/citation",
        headers=viewer_headers,
    )
    assert cite.status_code == 200
    assert "@article{pmid_39000111" in cite.json()["bibtex"]

    trials_with_results = client.get(
        "/api/v1/research/trials?has_results=true",
        headers=viewer_headers,
    )
    assert trials_with_results.status_code == 200
    assert trials_with_results.json()["total"] == 1
    assert trials_with_results.json()["items"][0]["record_type"] == "posted_trial_results"

    trials_proto = client.get(
        "/api/v1/research/trials?status=RECRUITING",
        headers=viewer_headers,
    )
    assert trials_proto.status_code == 200
    assert trials_proto.json()["items"][0]["record_type"] == "registered_protocol"

    # Viewer cannot save queries; researcher can and lists only own queries.
    assert (
        client.post(
            "/api/v1/research/saved-queries",
            headers=viewer_headers,
            json={"query_type": "publications", "title": "Ibuprofen"},
        ).status_code
        == 403
    )

    saved = client.post(
        "/api/v1/research/saved-queries",
        headers=res_headers,
        json={
            "query_type": "trials",
            "title": "Ibuprofen Completed Trials",
            "query_payload": {"q": "ibuprofen", "has_results": True},
        },
    )
    assert saved.status_code == 201
    assert len(client.get("/api/v1/research/saved-queries", headers=res_headers).json()) == 1
    assert len(client.get("/api/v1/research/saved-queries", headers=viewer_headers).json()) == 0
    engine.dispose()
