"""Integration tests for RAG upload, PDF parsing, ACL isolation, citations, and abstention."""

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
from app.models import Base  # noqa: E402
from app.repositories import user_repository  # noqa: E402


def _build_minimal_pdf(text: str) -> bytes:
    """Create a valid minimal single-page uncompressed PDF containing `text`."""
    stream_body = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        (
            f"4 0 obj\n<< /Length {len(stream_body)} >>\nstream\n".encode("latin-1")
            + stream_body
            + b"\nendstream\nendobj\n"
        ),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_start = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n"
        ).encode("latin-1")
    )
    return bytes(out)


def test_rag_upload_acl_isolation_citations_and_abstention(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'rag_api.db').as_posix()}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with factory() as session:
        seed_roles(session)
        user_repository.create_user(
            session,
            email="res_a@pharmaguard.test",
            full_name="Researcher A",
            password_hash=hash_password("PassA1234!"),
            role_names=["researcher"],
        )
        user_repository.create_user(
            session,
            email="res_b@pharmaguard.test",
            full_name="Researcher B",
            password_hash=hash_password("PassB1234!"),
            role_names=["researcher"],
        )
        user_repository.create_user(
            session,
            email="viewer@pharmaguard.test",
            full_name="Viewer",
            password_hash=hash_password("ViewerPass123!"),
            role_names=["viewer"],
        )
        session.commit()

    settings = Settings(
        app_env="test",
        secret_key="test-secret-key-with-at-least-32-bytes",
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

    token_a = client.post(
        "/api/v1/auth/login",
        json={"email": "res_a@pharmaguard.test", "password": "PassA1234!"},
    ).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    token_b = client.post(
        "/api/v1/auth/login",
        json={"email": "res_b@pharmaguard.test", "password": "PassB1234!"},
    ).json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    token_v = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@pharmaguard.test", "password": "ViewerPass123!"},
    ).json()["access_token"]
    headers_v = {"Authorization": f"Bearer {token_v}"}

    # Viewer cannot upload or query RAG.
    assert (
        client.post(
            "/api/v1/rag/query",
            headers=headers_v,
            json={"question": "What does ibuprofen cause?"},
        ).status_code
        == 403
    )

    # Disallowed executable upload must be rejected.
    bad_upload = client.post(
        "/api/v1/rag/documents",
        headers=headers_a,
        files={"file": ("malware.exe", b"MZ123", "application/octet-stream")},
    )
    assert bad_upload.status_code == 400

    # Upload private PDF for Researcher A.
    pdf_bytes = _build_minimal_pdf("Ibuprofen increases gastric ulcer risk in older adults.")
    up_a = client.post(
        "/api/v1/rag/documents",
        headers=headers_a,
        data={"title": "Private NSAID Brief", "visibility": "private"},
        files={"file": ("nsaid_brief.pdf", pdf_bytes, "application/pdf")},
    )
    assert up_a.status_code == 201
    doc_a_id = up_a.json()["id"]
    assert up_a.json()["page_count"] == 1
    assert up_a.json()["chunk_count"] >= 1

    # Researcher B must NOT see Researcher A's private document or retrieve from it.
    assert client.get("/api/v1/rag/documents", headers=headers_b).json() == []
    query_b = client.post(
        "/api/v1/rag/query",
        headers=headers_b,
        json={"question": "What risk does ibuprofen have for gastric ulcer?"},
    )
    assert query_b.status_code == 200
    assert query_b.json()["abstained"] is True

    # Researcher A retrieves grounded answer with resolved citation chunk & page.
    query_a = client.post(
        "/api/v1/rag/query",
        headers=headers_a,
        json={"question": "What risk does ibuprofen have for gastric ulcer?"},
    )
    assert query_a.status_code == 200
    qa_json = query_a.json()
    assert qa_json["abstained"] is False
    assert len(qa_json["citations"]) == 1
    cit = qa_json["citations"][0]
    assert cit["document_id"] == doc_a_id
    assert cit["page_number"] == 1

    chunk_resp = client.get(
        f"/api/v1/rag/documents/{doc_a_id}/chunks/{cit['chunk_id']}",
        headers=headers_a,
    )
    assert chunk_resp.status_code == 200
    assert "gastric ulcer" in chunk_resp.json()["content_text"].lower()

    # Researcher B cannot read chunk or delete Researcher A's document.
    assert (
        client.get(
            f"/api/v1/rag/documents/{doc_a_id}/chunks/{cit['chunk_id']}",
            headers=headers_b,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/rag/documents/{doc_a_id}", headers=headers_b).status_code == 403

    # Researcher A abstains on unrelated question.
    off_topic = client.post(
        "/api/v1/rag/query",
        headers=headers_a,
        json={"question": "Explain superconducting quantum computers."},
    )
    assert off_topic.status_code == 200
    assert off_topic.json()["abstained"] is True

    # Evaluation endpoint returns metrics.
    evals = client.get("/api/v1/rag/evaluations", headers=headers_v)
    assert evals.status_code == 200
    assert evals.json()["citation_resolution_rate"] == 1.0

    # Owner deletes cleanly.
    assert client.delete(f"/api/v1/rag/documents/{doc_a_id}", headers=headers_a).status_code == 204
    assert client.get("/api/v1/rag/documents", headers=headers_a).json() == []
    engine.dispose()
