"""SQLAlchemy 2.x declarative base class.

Domain tables (malaria observations, climate observations, medicines,
inventory batches, forecasts, recommendations) belong to Phase 3 and are
intentionally omitted in Phase 2.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""
