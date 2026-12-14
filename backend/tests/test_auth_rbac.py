"""Authentication, Argon2id, JWT revocation, rate-limiting, and RBAC tests."""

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

from app.api.routes.auth import get_login_rate_limiter  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.core.database import get_db_session  # noqa: E402
from app.core.security import SlidingWindowRateLimiter, hash_password, verify_password  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Base  # noqa: E402
from app.repositories import user_repository  # noqa: E402


def _build_test_client(tmp_path: Path, *, max_login_requests: int = 20):
    db_url = f"sqlite:///{(tmp_path / 'auth_test.db').as_posix()}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with factory() as session:
        seed_roles(session)
        user_repository.create_user(
            session,
            email="admin@pharmaguard.test",
            full_name="Admin User",
            password_hash=hash_password("StrongPass123!"),
            role_names=["admin"],
        )
        user_repository.create_user(
            session,
            email="researcher@pharmaguard.test",
            full_name="Research User",
            password_hash=hash_password("StrongPass123!"),
            role_names=["researcher"],
        )
        session.commit()

    test_settings = Settings(
        app_env="test",
        secret_key="test-secret-key-with-at-least-32-bytes",
        database_url=db_url,
    )
    limiter = SlidingWindowRateLimiter(max_requests=max_login_requests, window_seconds=60)

    app = create_app(test_settings)

    def _override_db():
        s = factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_login_rate_limiter] = lambda: limiter
    return TestClient(app), engine, factory


def test_argon2id_hashing_and_verification() -> None:
    hashed = hash_password("MySecurePass#2026")
    assert hashed.startswith("$argon2id$")
    assert verify_password("MySecurePass#2026", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_login_logout_revocation_and_audit_trail(tmp_path: Path) -> None:
    client, engine, _ = _build_test_client(tmp_path)

    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pharmaguard.test", "password": "WrongPassword1"},
    )
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "HTTP_401"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pharmaguard.test", "password": "StrongPass123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert login.json()["user"]["roles"] == ["admin"]

    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "admin@pharmaguard.test"

    logout = client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 204

    me_after = client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401

    # Re-login to verify failed & logout events were recorded in audit_logs.
    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pharmaguard.test", "password": "StrongPass123!"},
    )
    admin_headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    logs = client.get("/api/v1/admin/audit-logs", headers=admin_headers)
    assert logs.status_code == 200
    actions = {item["action"] for item in logs.json()["items"]}
    assert {"auth.login.failed", "auth.login.success", "auth.logout"} <= actions
    engine.dispose()


def test_rbac_blocks_non_admin_and_allows_admin_user_lifecycle(tmp_path: Path) -> None:
    client, engine, _ = _build_test_client(tmp_path)

    res_login = client.post(
        "/api/v1/auth/login",
        json={"email": "researcher@pharmaguard.test", "password": "StrongPass123!"},
    )
    res_headers = {"Authorization": f"Bearer {res_login.json()['access_token']}"}

    # Unauthenticated and non-admin requests to /admin/* must fail.
    assert client.get("/api/v1/admin/users").status_code == 401
    assert client.get("/api/v1/admin/users", headers=res_headers).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", headers=res_headers).status_code == 403

    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pharmaguard.test", "password": "StrongPass123!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    created = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "email": "analyst@pharmaguard.test",
            "full_name": "Safety Analyst",
            "password": "AnalystPass123!",
            "roles": ["analyst"],
        },
    )
    assert created.status_code == 201
    created_id = created.json()["id"]
    assert created.json()["roles"] == ["analyst"]

    duplicate = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "email": "analyst@pharmaguard.test",
            "full_name": "Safety Analyst",
            "password": "AnalystPass123!",
            "roles": ["analyst"],
        },
    )
    assert duplicate.status_code == 409

    updated = client.patch(
        f"/api/v1/admin/users/{created_id}",
        headers=admin_headers,
        json={"roles": ["analyst", "viewer"], "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["roles"] == ["analyst", "viewer"]
    assert updated.json()["is_active"] is False

    # Deactivated user cannot log in.
    blocked_login = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@pharmaguard.test", "password": "AnalystPass123!"},
    )
    assert blocked_login.status_code == 401
    engine.dispose()


def test_login_rate_limiter_enforces_429(tmp_path: Path) -> None:
    client, engine, _ = _build_test_client(tmp_path, max_login_requests=2)
    for _ in range(2):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@pharmaguard.test", "password": "WrongPassword1"},
        )
        assert resp.status_code == 401

    limited = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pharmaguard.test", "password": "StrongPass123!"},
    )
    assert limited.status_code == 429
    engine.dispose()
