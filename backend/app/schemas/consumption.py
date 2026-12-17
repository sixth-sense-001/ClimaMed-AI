"""Pydantic schemas for MedicineConsumption endpoints."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import ORMBaseSchema, normalize_optional_text


class MedicineConsumptionCreate(BaseModel):
    """Request payload for creating a historical medicine consumption record."""

    facility_medicine_id: int = Field(gt=0)
    period_start: date
    period_end: date
    quantity_dispensed: int = Field(ge=0)
    data_source: str | None = Field(default=None, max_length=160)
    is_simulated: bool = False

    @field_validator("data_source")
    @classmethod
    def clean_data_source(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)

    @model_validator(mode="after")
    def validate_period(self) -> "MedicineConsumptionCreate":
        if self.period_end < self.period_start:
            raise ValueError("period_end cannot precede period_start.")
        return self


class MedicineConsumptionUpdate(BaseModel):
    """Request payload for updating a historical medicine consumption record."""

    period_start: date | None = None
    period_end: date | None = None
    quantity_dispensed: int | None = Field(default=None, ge=0)
    data_source: str | None = Field(default=None, max_length=160)
    is_simulated: bool | None = None

    @field_validator("data_source")
    @classmethod
    def clean_data_source(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)

    @model_validator(mode="after")
    def validate_period(self) -> "MedicineConsumptionUpdate":
        if (
            self.period_start is not None
            and self.period_end is not None
            and self.period_end < self.period_start
        ):
            raise ValueError("period_end cannot precede period_start.")
        return self


class MedicineConsumptionResponse(ORMBaseSchema):
    """Serialized medicine consumption response."""

    id: int
    facility_medicine_id: int
    period_start: date
    period_end: date
    quantity_dispensed: int
    data_source: str | None
    is_simulated: bool
    created_at: datetime
    updated_at: datetime
