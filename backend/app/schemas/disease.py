"""Pydantic schemas for Disease summary and DiseaseObservation endpoints."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import (
    ORMBaseSchema,
    normalize_optional_text,
    normalize_required_text,
)


class DiseaseObservationCreate(BaseModel):
    """Request payload for creating a historical disease observation."""

    facility_id: int = Field(gt=0)
    disease_code: str = Field(min_length=1, max_length=64)
    disease_name: str = Field(min_length=1, max_length=160)
    period_start: date
    period_end: date
    reported_cases: int = Field(ge=0)
    data_source: str | None = Field(default=None, max_length=160)
    is_simulated: bool = False

    @field_validator("disease_code", "disease_name")
    @classmethod
    def validate_non_blank(cls, value: str, info) -> str:
        return normalize_required_text(value, info.field_name)

    @field_validator("data_source")
    @classmethod
    def clean_data_source(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)

    @model_validator(mode="after")
    def validate_period(self) -> "DiseaseObservationCreate":
        if self.period_end < self.period_start:
            raise ValueError("period_end cannot precede period_start.")
        return self


class DiseaseObservationUpdate(BaseModel):
    """Request payload for updating a disease observation."""

    disease_code: str | None = Field(default=None, min_length=1, max_length=64)
    disease_name: str | None = Field(default=None, min_length=1, max_length=160)
    period_start: date | None = None
    period_end: date | None = None
    reported_cases: int | None = Field(default=None, ge=0)
    data_source: str | None = Field(default=None, max_length=160)
    is_simulated: bool | None = None

    @field_validator("disease_code", "disease_name")
    @classmethod
    def validate_optional_non_blank(cls, value: str | None, info) -> str | None:
        if value is None:
            return None
        return normalize_required_text(value, info.field_name)

    @field_validator("data_source")
    @classmethod
    def clean_data_source(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)

    @model_validator(mode="after")
    def validate_period(self) -> "DiseaseObservationUpdate":
        if (
            self.period_start is not None
            and self.period_end is not None
            and self.period_end < self.period_start
        ):
            raise ValueError("period_end cannot precede period_start.")
        return self


class DiseaseObservationResponse(ORMBaseSchema):
    """Serialized disease observation response."""

    id: int
    facility_id: int
    disease_code: str
    disease_name: str
    period_start: date
    period_end: date
    reported_cases: int
    data_source: str | None
    is_simulated: bool
    created_at: datetime
    updated_at: datetime


class DiseaseSummaryResponse(BaseModel):
    """Distinct tracked disease summary derived from stored observations."""

    disease_code: str
    disease_name: str
    observation_count: int = Field(ge=0)
