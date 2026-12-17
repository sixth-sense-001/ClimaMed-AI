"""Demonstration-mode authentication endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import AuthContext, get_auth_context
from app.core.security import DEMO_USERS, issue_demo_token

router = APIRouter(prefix="/auth", tags=["auth"])


class DemoLoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class DemoUserPublic(BaseModel):
    username: str
    role: str
    display_name: str
    facility_code: str | None


class DemoLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    mode: str = "demo"
    user: DemoUserPublic


class DemoAccountInfo(BaseModel):
    username: str
    role: str
    display_name: str


class AuthMeResponse(BaseModel):
    authenticated: bool
    mode: str
    user: dict[str, Any] | None = None
    demo_accounts: list[DemoAccountInfo]


@router.get("/demo-accounts", response_model=list[DemoAccountInfo])
def list_demo_accounts() -> list[DemoAccountInfo]:
    """List the fixed demonstration accounts (no secrets exposed)."""
    return [
        DemoAccountInfo(
            username=username,
            role=info["role"],
            display_name=info["display_name"],
        )
        for username, info in DEMO_USERS.items()
    ]


@router.post("/login", response_model=DemoLoginResponse)
def demo_login(payload: DemoLoginRequest) -> DemoLoginResponse:
    """Authenticate against the fixed demo accounts and issue a demo token."""
    account = DEMO_USERS.get(payload.username.strip().lower())
    if account is None or account["password"] != payload.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid demo credentials.",
        )
    return DemoLoginResponse(
        access_token=issue_demo_token(payload.username.strip().lower()),
        user=DemoUserPublic(
            username=payload.username.strip().lower(),
            role=account["role"],
            display_name=account["display_name"],
            facility_code=account["facility_code"],
        ),
    )


@router.get("/me", response_model=AuthMeResponse)
def auth_me(auth: AuthContext = Depends(get_auth_context)) -> AuthMeResponse:
    """Return the current auth context plus demo account hints for the UI."""
    return AuthMeResponse(
        authenticated=auth.authenticated,
        mode=auth.mode,
        user=auth.user,
        demo_accounts=[
            DemoAccountInfo(
                username=username,
                role=info["role"],
                display_name=info["display_name"],
            )
            for username, info in DEMO_USERS.items()
        ],
    )
