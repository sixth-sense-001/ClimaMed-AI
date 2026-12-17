"""Pydantic schemas for Facility endpoints."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMBaseSchema, normalize_required_text


class FacilityCreate(BaseModel):
    """Request payload for creating a pilot healthcare facility."""

    name: str = Field(min_length=1, max_length=200)
    facility_code: str = Field(min_length=1, max_length=64)
    district: str = Field(min_length=1, max_length=120)
    province_or_region: str = Field(min_length=1, max_length=120)
    country: str = Field(min_length=1, max_length=120)
    facility_type: str = Field(min_length=1, max_length=80)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    is_active: bool = True

    @field_validator(
        "name",
        "facility_code",
        "district",
        "province_or_region",
        "country",
        "facility_type",
    )
    @classmethod
    def validate_non_blank(cls, value: str, info) -> str:
        return normalize_required_text(value, info.field_name)


class FacilityUpdate(BaseModel):
    """Request payload for partially updating a facility."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    facility_code: str | None = Field(default=None, min_length=1, max_length=64)
    district: str | None = Field(default=None, min_length=1, max_length=120)
    province_or_region: str | None = Field(default=None, min_length=1, max_length=120)
    country: str | None = Field(default=None, min_length=1, max_length=120)
    facility_type: str | None = Field(default=None, min_length=1, max_length=80)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    is_active: bool | None = None

    @field_validator(
        "name",
        "facility_code",
        "district",
        "province_or_region",
        "country",
        "facility_type",
    )
    @classmethod
    def validate_optional_non_blank(cls, value: str | None, info) -> str | None:
        if value is None:
            return None
        return normalize_required_text(value, info.field_name)


class FacilityResponse(ORMBaseSchema):
    """Serialized facility response."""

    id: int
    name: str
    facility_code: str
    district: str
    province_or_region: str
    country: str
    facility_type: str
    latitude: float | None
    longitude: float | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
