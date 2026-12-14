"""Tests for health, readiness, info, and request-ID middleware."""

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app
from app.schemas.health import ReadinessCheck


def _make_client(settings: Settings) -> TestClient:
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)


def test_health_endpoint_returns_ok() -> None:
    client = _make_client(Settings(app_env="test", _env_file=None))

    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["app_name"] == "PharmaGuard AI"
    assert response.headers.get("X-Request-ID", "").startswith("req_")


def test_readiness_returns_503_when_database_unconfigured() -> None:
    client = _make_client(Settings(app_env="test", database_url=None, _env_file=None))

    response = client.get("/ready")
    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"]["configured"] is False
    assert payload["database"]["connected"] is False


def test_readiness_returns_200_when_database_ready(monkeypatch) -> None:
    def fake_check(_settings: Settings) -> ReadinessCheck:
        return ReadinessCheck(
            configured=True,
            connected=True,
            pgvector_available=True,
            detail="PostgreSQL connection succeeded.",
        )

    monkeypatch.setattr("app.api.routes.health.check_database_readiness", fake_check)
    client = _make_client(
        Settings(
            app_env="test",
            database_url="postgresql+psycopg://test/db",
            _env_file=None,
        )
    )

    response = client.get("/ready")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["database"]["pgvector_available"] is True


def test_platform_info_includes_safety_disclaimer() -> None:
    client = _make_client(Settings(app_env="test", _env_file=None))

    response = client.get("/api/v1/info")
    assert response.status_code == 200
    payload = response.json()
    assert "Not a medical device" in payload["safety_disclaimer"]
