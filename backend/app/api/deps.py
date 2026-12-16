"""Shared FastAPI dependencies."""

from app.core.config import Settings, get_settings
from app.core.security import AuthContext, get_auth_context
from app.db.session import get_db

__all__ = ["AuthContext", "Settings", "get_auth_context", "get_db", "get_settings"]
