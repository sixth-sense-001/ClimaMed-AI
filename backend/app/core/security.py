"""Minimal authentication preparation hooks for future phases.

Phase 2 deliberately avoids implementing user accounts, credentials, or RBAC.
This module establishes a clean dependency boundary so authentication can be
introduced in a later phase without restructuring route signatures.
"""

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status

from app.core.config import Settings, get_settings


@dataclass(frozen=True)
class AuthContext:
    """Represents the current request's authentication state."""

    authenticated: bool
    mode: str


def get_auth_context(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    """Resolve request authentication context.

    When ``AUTH_ENABLED`` is False (the Phase 2 default), requests run in
    unauthenticated research-prototype mode. When enabled in future phases,
    token or session validation will plug in here.
    """
    if not settings.auth_enabled:
        return AuthContext(authenticated=False, mode="prototype_unauthenticated")

    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required when AUTH_ENABLED is true.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Authentication verification is reserved for a later implementation phase.",
    )
