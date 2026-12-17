"""Pydantic schemas for ClimateObservation endpoints."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMBaseSchema, normalize_optional_text


class ClimateObservationCreate(BaseModel):
    """Request payload for creating a historical climate observation."""

    facility_id: int = Field(gt=0)
    observed_on: date
    rainfall_mm: float | None = Field(default=None, ge=0.0)
    mean_temperature_c: float | None = Field(default=None, ge=-50.0, le=60.0)
    relative_humidity_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    data_source: str | None = Field(default=None, max_length=160)
    is_simulated: bool = False

    @field_validator("data_source")
    @classmethod
    def clean_data_source(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)


class ClimateObservationUpdate(BaseModel):
    """Request payload for partially updating a climate observation."""

    observed_on: date | None = None
    rainfall_mm: float | None = Field(default=None, ge=0.0)
    mean_temperature_c: float | None = Field(default=None, ge=-50.0, le=60.0)
    relative_humidity_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    data_source: str | None = Field(default=None, max_length=160)
    is_simulated: bool | None = None

    @field_validator("data_source")
    @classmethod
    def clean_data_source(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)


class ClimateObservationResponse(ORMBaseSchema):
    """Serialized climate observation response."""

    id: int
    facility_id: int
    observed_on: date
    rainfall_mm: float | None
    mean_temperature_c: float | None
    relative_humidity_pct: float | None
    data_source: str | None
    is_simulated: bool
    created_at: datetime
    updated_at: datetime
