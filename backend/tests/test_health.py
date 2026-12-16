"""Tests for application startup, health endpoint, and database connectivity."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import check_database_connection, get_db
from app.main import create_app


def test_root_endpoint(client: TestClient) -> None:
    """Root endpoint should return service metadata and health path."""
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "ClimaMed AI API"
    assert payload["health_endpoint"] == "/api/v1/health"


def test_health_endpoint_ok(client: TestClient) -> None:
    """Health endpoint should report ok status and connected SQLite database."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "ClimaMed AI API"
    assert payload["auth_mode"] == "prototype_unauthenticated"
    assert payload["database"]["status"] == "connected"
    assert payload["database"]["dialect"] == "sqlite"
    assert payload["database"]["detail"] is None
    assert "timestamp" in payload


def test_database_connectivity_helper(db_session: Session) -> None:
    """Direct database connectivity helper should succeed against SQLite."""
    is_connected, detail = check_database_connection(db_session)
    assert is_connected is True
    assert detail is None


def test_get_db_session_generator() -> None:
    """get_db dependency should yield a working SQLAlchemy Session and close cleanly."""
    gen = get_db()
    session = next(gen)
    try:
        is_connected, detail = check_database_connection(session)
        assert is_connected is True
        assert detail is None
    finally:
        gen.close()


def test_health_endpoint_degraded_when_database_unavailable(monkeypatch) -> None:
    """Health endpoint should return 503 degraded payload when DB probe fails."""
    app = create_app()

    def failing_probe(_db: Session) -> tuple[bool, str | None]:
        return False, "simulated failure"

    monkeypatch.setattr(
        "app.api.v1.endpoints.health.check_database_connection",
        failing_probe,
    )

    with TestClient(app) as test_client:
        response = test_client.get("/api/v1/health")

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"]["status"] == "disconnected"
    assert payload["database"]["detail"] == "Database connectivity check failed."


def test_cors_allows_local_vite_origin(client: TestClient) -> None:
    """CORS middleware should allow requests from the local Vite dev origin."""
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
