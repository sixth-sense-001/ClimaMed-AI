"""Tests for configuration, authentication preparation, and Alembic setup."""

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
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

    from app.core.config import get_settings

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
    assert bearer_response.status_code == 501


def test_declarative_base_initialized_without_phase3_tables() -> None:
    """Phase 2 Base metadata should initialize cleanly with no domain tables yet."""
    assert isinstance(Base.metadata.tables, dict)
    assert len(Base.metadata.tables) == 0
