"""Shared Pydantic schema helpers and pagination envelopes."""

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


def normalize_required_text(value: str, field_name: str = "value") -> str:
    """Strip surrounding whitespace and reject blank strings."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be blank.")
    return cleaned


def normalize_optional_text(value: str | None) -> str | None:
    """Strip surrounding whitespace from optional strings; convert blank to None."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class ORMBaseSchema(BaseModel):
    """Base schema configured for SQLAlchemy ORM attribute extraction."""

    model_config = ConfigDict(from_attributes=True)


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated collection response."""

    items: list[T]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
