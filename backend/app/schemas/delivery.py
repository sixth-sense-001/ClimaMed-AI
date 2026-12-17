"""Pydantic schemas for Delivery and DeliveryItem endpoints."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import DeliveryStatus
from app.schemas.common import ORMBaseSchema, normalize_optional_text


class DeliveryItemCreate(BaseModel):
    """Request payload for adding a medicine line item to a delivery."""

    facility_medicine_id: int = Field(gt=0)
    quantity_ordered: int = Field(ge=0)
    quantity_received: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_quantities(self) -> "DeliveryItemCreate":
        if self.quantity_received > self.quantity_ordered:
            raise ValueError("quantity_received cannot exceed quantity_ordered.")
        return self


class DeliveryItemUpdate(BaseModel):
    """Request payload for updating a delivery line item."""

    quantity_ordered: int | None = Field(default=None, ge=0)
    quantity_received: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_quantities(self) -> "DeliveryItemUpdate":
        if (
            self.quantity_ordered is not None
            and self.quantity_received is not None
            and self.quantity_received > self.quantity_ordered
        ):
            raise ValueError("quantity_received cannot exceed quantity_ordered.")
        return self


class DeliveryItemResponse(ORMBaseSchema):
    """Serialized delivery line item response."""

    id: int
    delivery_id: int
    facility_medicine_id: int
    quantity_ordered: int
    quantity_received: int
    created_at: datetime
    updated_at: datetime


class DeliveryCreate(BaseModel):
    """Request payload for creating a medicine delivery header."""

    facility_id: int = Field(gt=0)
    delivery_reference: str | None = Field(default=None, max_length=80)
    supplier_name: str | None = Field(default=None, max_length=160)
    ordered_date: date | None = None
    received_date: date | None = None
    delivery_status: DeliveryStatus = DeliveryStatus.PENDING
    notes: str | None = Field(default=None, max_length=500)
    is_simulated: bool = False

    @field_validator("delivery_reference", "supplier_name", "notes")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)

    @model_validator(mode="after")
    def validate_dates(self) -> "DeliveryCreate":
        if (
            self.ordered_date is not None
            and self.received_date is not None
            and self.received_date < self.ordered_date
        ):
            raise ValueError("received_date cannot precede ordered_date.")
        return self


class DeliveryUpdate(BaseModel):
    """Request payload for partially updating a delivery header."""

    delivery_reference: str | None = Field(default=None, max_length=80)
    supplier_name: str | None = Field(default=None, max_length=160)
    ordered_date: date | None = None
    received_date: date | None = None
    delivery_status: DeliveryStatus | None = None
    notes: str | None = Field(default=None, max_length=500)
    is_simulated: bool | None = None

    @field_validator("delivery_reference", "supplier_name", "notes")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)

    @model_validator(mode="after")
    def validate_dates(self) -> "DeliveryUpdate":
        if (
            self.ordered_date is not None
            and self.received_date is not None
            and self.received_date < self.ordered_date
        ):
            raise ValueError("received_date cannot precede ordered_date.")
        return self


class DeliveryResponse(ORMBaseSchema):
    """Serialized delivery response including line items."""

    id: int
    facility_id: int
    delivery_reference: str | None
    supplier_name: str | None
    ordered_date: date | None
    received_date: date | None
    delivery_status: DeliveryStatus
    notes: str | None
    is_simulated: bool
    created_at: datetime
    updated_at: datetime
    items: list[DeliveryItemResponse] = Field(default_factory=list)
