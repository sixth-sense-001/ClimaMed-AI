"""Health-check endpoint verifying application and database connectivity."""

from datetime import datetime, timezone
import logging
from typing import Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import Settings, get_db, get_settings
from app.db.session import check_database_connection

logger = logging.getLogger(__name__)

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
) -> HealthResponse:
    """Return service status and live database connectivity verification."""
    is_connected, error_detail = check_database_connection(db)
    dialect = db.bind.dialect.name if db.bind is not None else "unknown"
    auth_mode = "enabled" if settings.auth_enabled else "prototype_unauthenticated"

    detail: str | None = None
    if not is_connected:
        logger.error("Database connectivity check failed: %s", error_detail)
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        if settings.debug and settings.environment.lower() != "production":
            detail = error_detail or "Database connectivity check failed."
        else:
            detail = "Database connectivity check failed."

    return HealthResponse(
        status="ok" if is_connected else "degraded",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        auth_mode=auth_mode,
        database=DatabaseHealth(
            status="connected" if is_connected else "disconnected",
            dialect=dialect,
            detail=detail,
        ),
        timestamp=datetime.now(timezone.utc),
    )
