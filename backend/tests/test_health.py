"""Tests for the Phase 2A health endpoint and safe database configuration."""

from fastapi.testclient import TestClient

from app.core.database import check_database_health, normalize_database_url


def test_health_endpoint_without_database_url(client: TestClient, monkeypatch) -> None:
    """Health endpoint should succeed cleanly when DATABASE_URL is not configured yet."""
    monkeypatch.setattr(
        "app.api.v1.health.check_database_health",
        lambda: {
            "configured": False,
            "status": "not_configured",
            "detail": "DATABASE_URL is not set yet.",
        },
    )

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "GramaKart API"
    assert payload["database"]["status"] == "not_configured"


def test_health_endpoint_with_connected_database(client: TestClient, monkeypatch) -> None:
    """Health endpoint reports connected when the database probe succeeds."""
    monkeypatch.setattr(
        "app.api.v1.health.check_database_health",
        lambda: {"configured": True, "status": "connected"},
    )

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["database"] == {"configured": True, "status": "connected"}


def test_check_database_health_handles_none_engine(monkeypatch) -> None:
    """When no database engine is configured, check_database_health returns not_configured."""
    monkeypatch.setattr("app.core.database._engine", None)
    result = check_database_health(engine=None)
    assert result["status"] == "not_configured"
    assert result["configured"] is False


def test_normalize_database_url_uses_psycopg_v3() -> None:
    """Supabase postgres:// and postgresql:// URLs map to postgresql+psycopg://."""
    assert (
        normalize_database_url("postgres://user:pass@host:5432/postgres")
        == "postgresql+psycopg://user:pass@host:5432/postgres"
    )
    assert (
        normalize_database_url("postgresql://user:pass@host:5432/postgres")
        == "postgresql+psycopg://user:pass@host:5432/postgres"
    )
    assert (
        normalize_database_url("postgresql+psycopg://user:pass@host:5432/postgres")
        == "postgresql+psycopg://user:pass@host:5432/postgres"
    )
