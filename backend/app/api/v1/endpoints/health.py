"""Health-check endpoint verifying application and database connectivity."""

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, Settings, get_auth_context, get_db, get_settings
from app.db.session import check_database_connection

router = APIRouter(tags=["health"])


class DatabaseHealth(BaseModel):
    """Structured database connectivity details."""

    status: Literal["connected", "disconnected"]
    dialect: str
    detail: str | None = None


class HealthResponse(BaseModel):
    """Structured API health-check payload."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    auth_mode: str
    database: DatabaseHealth
    timestamp: datetime


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check application and database health",
)
def get_health(
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    auth_context: AuthContext = Depends(get_auth_context),
) -> HealthResponse:
    """Return service status and live database connectivity verification."""
    is_connected, error_detail = check_database_connection(db)
    dialect = db.bind.dialect.name if db.bind is not None else "unknown"

    if not is_connected:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status="ok" if is_connected else "degraded",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        auth_mode=auth_context.mode,
        database=DatabaseHealth(
            status="connected" if is_connected else "disconnected",
            dialect=dialect,
            detail=None if is_connected else "Database connectivity check failed.",
        ),
        timestamp=datetime.now(timezone.utc),
    )
