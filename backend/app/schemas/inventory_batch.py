"""Pydantic schemas for InventoryBatch endpoints."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import ORMBaseSchema, normalize_required_text


class InventoryBatchCreate(BaseModel):
    """Request payload for creating an inventory batch record."""

    facility_medicine_id: int = Field(gt=0)
    batch_number: str = Field(min_length=1, max_length=80)
    quantity_received: int = Field(ge=0)
    quantity_remaining: int = Field(ge=0)
    received_date: date
    expiry_date: date
    unit_cost: float | None = Field(default=None, ge=0.0)
    is_simulated: bool = False

    @field_validator("batch_number")
    @classmethod
    def validate_batch_number(cls, value: str) -> str:
        return normalize_required_text(value, "batch_number")

    @model_validator(mode="after")
    def validate_batch_invariants(self) -> "InventoryBatchCreate":
        if self.quantity_remaining > self.quantity_received:
            raise ValueError("quantity_remaining cannot exceed quantity_received.")
        if self.expiry_date < self.received_date:
            raise ValueError("expiry_date cannot precede received_date.")
        return self


class InventoryBatchUpdate(BaseModel):
    """Request payload for updating an inventory batch record."""

    batch_number: str | None = Field(default=None, min_length=1, max_length=80)
    quantity_received: int | None = Field(default=None, ge=0)
    quantity_remaining: int | None = Field(default=None, ge=0)
    received_date: date | None = None
    expiry_date: date | None = None
    unit_cost: float | None = Field(default=None, ge=0.0)
    is_simulated: bool | None = None

    @field_validator("batch_number")
    @classmethod
    def validate_optional_batch_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return normalize_required_text(value, "batch_number")

    @model_validator(mode="after")
    def validate_batch_invariants(self) -> "InventoryBatchUpdate":
        if (
            self.quantity_received is not None
            and self.quantity_remaining is not None
            and self.quantity_remaining > self.quantity_received
        ):
            raise ValueError("quantity_remaining cannot exceed quantity_received.")
        if (
            self.received_date is not None
            and self.expiry_date is not None
            and self.expiry_date < self.received_date
        ):
            raise ValueError("expiry_date cannot precede received_date.")
        return self


class InventoryBatchResponse(ORMBaseSchema):
    """Serialized inventory batch response."""

    id: int
    facility_medicine_id: int
    batch_number: str
    quantity_received: int
    quantity_remaining: int
    received_date: date
    expiry_date: date
    unit_cost: float | None
    is_simulated: bool
    created_at: datetime
    updated_at: datetime
