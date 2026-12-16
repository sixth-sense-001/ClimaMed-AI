"""Tests for application startup, health endpoint, and database connectivity."""

from collections.abc import Generator
import logging
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.db import session as db_session_module
from app.db.session import check_database_connection, get_db
from app.main import create_app


def test_root_endpoint(client: TestClient) -> None:
    """Root endpoint should return service metadata and health path."""
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "ClimaMed AI API"
    assert payload["health_endpoint"] == "/api/v1/health"


def test_health_endpoint_ok_auth_disabled(client: TestClient) -> None:
    """Health endpoint should report ok and prototype_unauthenticated when AUTH_ENABLED=false."""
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


def test_health_endpoint_remains_public_when_auth_enabled(
    db_session: Session,
) -> None:
    """GET /api/v1/health must remain publicly accessible even when AUTH_ENABLED=true."""
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def override_settings() -> Settings:
        return Settings(auth_enabled=True)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_settings

    try:
        with TestClient(app) as test_client:
            response = test_client.get("/api/v1/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["auth_mode"] == "enabled"
    assert payload["database"]["status"] == "connected"


def test_database_connectivity_helper(db_session: Session) -> None:
    """Direct database connectivity helper should succeed against SQLite."""
    is_connected, detail = check_database_connection(db_session)
    assert is_connected is True
    assert detail is None


def test_get_db_session_generator(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """get_db dependency should yield a working Session against an isolated temp SQLite DB."""
    temp_db = tmp_path / "isolated_session.db"
    temp_engine = create_engine(
        f"sqlite:///{temp_db.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TempSessionLocal = sessionmaker(
        bind=temp_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )
    monkeypatch.setattr(db_session_module, "SessionLocal", TempSessionLocal)

    gen = get_db()
    session = next(gen)
    try:
        assert session.bind is temp_engine
        is_connected, detail = check_database_connection(session)
        assert is_connected is True
        assert detail is None
    finally:
        gen.close()
        temp_engine.dispose()


def test_health_endpoint_degraded_in_development_logs_and_shows_detail(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Development DB failure returns 503, logs detail, and surfaces diagnostic detail."""
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def override_settings() -> Settings:
        return Settings(environment="development", debug=True)

    def failing_probe(_db: Session) -> tuple[bool, str | None]:
        return False, "simulated sqlite failure"

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_settings
    monkeypatch.setattr(
        "app.api.v1.endpoints.health.check_database_connection",
        failing_probe,
    )

    try:
        with caplog.at_level(logging.ERROR):
            with TestClient(app) as test_client:
                response = test_client.get("/api/v1/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"]["status"] == "disconnected"
    assert payload["database"]["detail"] == "simulated sqlite failure"
    assert "simulated sqlite failure" in caplog.text


def test_health_endpoint_degraded_in_production_hides_raw_error(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Production DB failure returns 503, logs raw detail server-side, and hides raw error."""
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def override_settings() -> Settings:
        return Settings(environment="production", debug=False)

    def failing_probe(_db: Session) -> tuple[bool, str | None]:
        return False, "sensitive internal sqlite path error"

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_settings
    monkeypatch.setattr(
        "app.api.v1.endpoints.health.check_database_connection",
        failing_probe,
    )

    try:
        with caplog.at_level(logging.ERROR):
            with TestClient(app) as test_client:
                response = test_client.get("/api/v1/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"]["status"] == "disconnected"
    assert payload["database"]["detail"] == "Database connectivity check failed."
    assert "sensitive internal sqlite path error" not in response.text
    assert "sensitive internal sqlite path error" in caplog.text


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
)
def test_cors_allows_local_vite_origins(client: TestClient, origin: str) -> None:
    """CORS middleware should allow local Vite dev and preview origins."""
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == origin
