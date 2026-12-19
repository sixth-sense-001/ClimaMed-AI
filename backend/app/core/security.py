"""Demonstration-mode authentication for the ClimaMed AI prototype.

This module implements a clearly-labelled DEMO authentication mechanism:

- A fixed set of demo user accounts (no real credentials, no password storage).
- Stateless HMAC-signed bearer tokens with a 12-hour expiry.
- ``AUTH_ENABLED=false`` (the default) keeps the Phase-2 unauthenticated
  prototype mode; demo login is still available for the UI flow and the issued
  tokens are validated whenever a client presents them.

This is NOT production authentication. It exists so the prototype can
demonstrate login, roles, and facility selection.
"""

import base64
import binascii
import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field
from typing import Any

from fastapi import Depends, HTTPException, Request, status

from app.core.config import Settings, get_settings

# Fixed demonstration accounts. Passwords are demo-only and documented in the UI.
DEMO_USERS: dict[str, dict[str, Any]] = {
    "pharmacist": {
        "password": "demo123",
        "role": "facility_pharmacist",
        "display_name": "Demo Pharmacist",
        "facility_code": "DEMO-FAC-01",
    },
    "store_manager": {
        "password": "demo123",
        "role": "store_manager",
        "display_name": "Demo Store Manager",
        "facility_code": "DEMO-FAC-01",
    },
    "admin": {
        "password": "demo123",
        "role": "administrator",
        "display_name": "Demo Administrator",
        "facility_code": None,
    },
    "judge": {
        "password": "demo123",
        "role": "facility_pharmacist",
        "display_name": "Judge Demo Reviewer",
        "facility_code": "DEMO-FAC-01",
    },
}

_TOKEN_TTL_SECONDS = 12 * 60 * 60
_DEMO_SECRET = "climamed-demo-only-not-a-secret"


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def issue_demo_token(username: str) -> str:
    """Issue a signed demo bearer token for a known demo user."""
    payload = {
        "sub": username,
        "role": DEMO_USERS[username]["role"],
        "name": DEMO_USERS[username]["display_name"],
        "iat": int(time.time()),
        "exp": int(time.time()) + _TOKEN_TTL_SECONDS,
    }
    body = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(_DEMO_SECRET.encode(), body.encode(), hashlib.sha256).digest()
    return f"{body}.{_b64url_encode(sig)}"


def verify_demo_token(token: str) -> dict[str, Any] | None:
    """Return token claims if valid and unexpired, else None."""
    try:
        body, sig = token.split(".", 1)
        expected = hmac.new(_DEMO_SECRET.encode(), body.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(_b64url_decode(sig), expected):
            return None
        claims = json.loads(_b64url_decode(body))
    except (ValueError, TypeError, json.JSONDecodeError, binascii.Error):
        return None
    if claims.get("exp", 0) < time.time():
        return None
    if claims.get("sub") not in DEMO_USERS:
        return None
    return claims


@dataclass(frozen=True)
class AuthContext:
    """Represents the current request's authentication state."""

    authenticated: bool
    mode: str
    user: dict[str, Any] | None = field(default=None)


def get_auth_context(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    """Resolve request authentication context.

    - A valid demo bearer token always yields an authenticated demo context.
    - When ``AUTH_ENABLED`` is False and no token is presented, requests run in
      unauthenticated prototype mode (Phase-2 behaviour preserved).
    - When ``AUTH_ENABLED`` is True and no valid token is presented, 401.
    """
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        claims = verify_demo_token(auth_header.removeprefix("Bearer ").strip())
        if claims is not None:
            return AuthContext(
                authenticated=True,
                mode="demo",
                user={
                    "username": claims["sub"],
                    "role": claims["role"],
                    "display_name": claims["name"],
                    "facility_code": DEMO_USERS[claims["sub"]].get("facility_code"),
                },
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired demo token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not settings.auth_enabled:
        return AuthContext(authenticated=False, mode="prototype_unauthenticated")

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required when AUTH_ENABLED is true.",
        headers={"WWW-Authenticate": "Bearer"},
    )
