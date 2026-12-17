"""Pydantic schemas for StockMovement endpoints."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.enums import MovementType
from app.schemas.common import ORMBaseSchema, normalize_optional_text


class StockMovementCreate(BaseModel):
    """Request payload for recording an auditable inventory movement.

    ``quantity`` is always a positive magnitude (> 0); ``movement_type`` defines
    the operational meaning of the movement.
    """

    inventory_batch_id: int = Field(gt=0)
    movement_type: MovementType
    quantity: int = Field(gt=0)
    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=500)
    occurred_at: datetime | None = None
    is_simulated: bool = False

    @field_validator("reference", "notes")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)


class StockMovementUpdate(BaseModel):
    """Request payload for updating non-core audit annotations on a stock movement."""

    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("reference", "notes")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)


class StockMovementResponse(ORMBaseSchema):
    """Serialized stock movement response."""

    id: int
    inventory_batch_id: int
    movement_type: MovementType
    quantity: int
    reference: str | None
    notes: str | None
    occurred_at: datetime
    is_simulated: bool
    created_at: datetime
