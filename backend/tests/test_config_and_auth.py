"""Tests for configuration, authentication preparation, and Alembic setup."""

from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.core.config import BACKEND_DIR, Settings, get_settings
from app.core.security import AuthContext, get_auth_context
from app.db.base import Base


def test_auth_context_default_prototype_mode() -> None:
    """When AUTH_ENABLED is False, auth context runs in prototype mode."""
    app = FastAPI()

    @app.get("/protected-check")
    def protected_check(
        auth: AuthContext = Depends(get_auth_context),
    ) -> dict[str, object]:
        return {"authenticated": auth.authenticated, "mode": auth.mode}

    with TestClient(app) as client:
        response = client.get("/protected-check")

    assert response.status_code == 200
    assert response.json() == {
        "authenticated": False,
        "mode": "prototype_unauthenticated",
    }


def test_auth_context_requires_header_when_enabled() -> None:
    """When AUTH_ENABLED is True, missing Authorization header returns 401."""
    app = FastAPI()

    def enabled_settings() -> Settings:
        return Settings(auth_enabled=True)

    app.dependency_overrides[get_settings] = enabled_settings

    @app.get("/protected-check")
    def protected_check(
        auth: AuthContext = Depends(get_auth_context),
    ) -> dict[str, object]:
        return {"authenticated": auth.authenticated, "mode": auth.mode}

    with TestClient(app) as client:
        missing_response = client.get("/protected-check")
        bearer_response = client.get(
            "/protected-check",
            headers={"Authorization": "Bearer placeholder"},
        )

    assert missing_response.status_code == 401
    # An invalid/expired demo token is rejected with 401.
    assert bearer_response.status_code == 401


def test_declarative_base_contains_domain_tables() -> None:
    """Base metadata should register the Phase-3 domain and simulation tables."""
    assert isinstance(Base.metadata.tables, dict)
    expected = {
        "facilities", "medicines", "facility_medicines", "medicine_consumptions",
        "inventory_batches", "stock_movements", "deliveries", "delivery_items",
        "disease_observations", "climate_observations",
        "simulation_scenarios", "simulation_runs",
    }
    assert expected.issubset(set(Base.metadata.tables))


def test_settings_resolve_paths_independently_of_cwd(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Default SQLite URL and .env path should anchor to backend/ regardless of cwd."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    settings = Settings()
    expected_db = (BACKEND_DIR / "climamed.db").as_posix()
    assert settings.database_url == f"sqlite:///{expected_db}"
    assert settings.model_config.get("env_file") == BACKEND_DIR / ".env"


def test_settings_preserve_database_url_env_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Explicit DATABASE_URL environment override must be preserved."""
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./custom_override.db")
    settings = Settings()
    assert settings.database_url == "sqlite:///./custom_override.db"


def test_malformed_cors_json_raises_clear_value_error() -> None:
    """Malformed JSON in CORS_ORIGINS should raise a descriptive ValidationError."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(cors_origins="[http://localhost:5173]")

    assert "Invalid JSON in CORS_ORIGINS" in str(exc_info.value)
