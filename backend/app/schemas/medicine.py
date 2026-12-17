"""Pydantic schemas for Medicine endpoints."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import (
    ORMBaseSchema,
    normalize_optional_text,
    normalize_required_text,
)


class MedicineCreate(BaseModel):
    """Request payload for creating a medicine catalogue record."""

    product_code: str = Field(min_length=1, max_length=64)
    generic_name: str = Field(min_length=1, max_length=200)
    formulation: str | None = Field(default=None, max_length=120)
    strength: str | None = Field(default=None, max_length=80)
    medicine_category: str = Field(min_length=1, max_length=120)
    inventory_unit: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool = True

    @field_validator(
        "product_code", "generic_name", "medicine_category", "inventory_unit"
    )
    @classmethod
    def validate_non_blank(cls, value: str, info) -> str:
        return normalize_required_text(value, info.field_name)

    @field_validator("formulation", "strength", "description")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)


class MedicineUpdate(BaseModel):
    """Request payload for partially updating a medicine record."""

    product_code: str | None = Field(default=None, min_length=1, max_length=64)
    generic_name: str | None = Field(default=None, min_length=1, max_length=200)
    formulation: str | None = Field(default=None, max_length=120)
    strength: str | None = Field(default=None, max_length=80)
    medicine_category: str | None = Field(default=None, min_length=1, max_length=120)
    inventory_unit: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None

    @field_validator(
        "product_code", "generic_name", "medicine_category", "inventory_unit"
    )
    @classmethod
    def validate_optional_non_blank(cls, value: str | None, info) -> str | None:
        if value is None:
            return None
        return normalize_required_text(value, info.field_name)

    @field_validator("formulation", "strength", "description")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return normalize_optional_text(value)


class MedicineResponse(ORMBaseSchema):
    """Serialized medicine response."""

    id: int
    product_code: str
    generic_name: str
    formulation: str | None
    strength: str | None
    medicine_category: str
    inventory_unit: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
