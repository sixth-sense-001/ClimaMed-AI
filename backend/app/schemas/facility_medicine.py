"""Pydantic schemas for FacilityMedicine endpoints."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseSchema


class FacilityMedicineCreate(BaseModel):
    """Request payload linking a medicine to a facility."""

    facility_id: int = Field(gt=0)
    medicine_id: int = Field(gt=0)
    lead_time_days: int | None = Field(default=None, ge=0)
    safety_stock_quantity: int | None = Field(default=None, ge=0)
    reorder_threshold: int | None = Field(default=None, ge=0)
    is_active: bool = True


class FacilityMedicineUpdate(BaseModel):
    """Request payload for updating facility-medicine stocking parameters."""

    lead_time_days: int | None = Field(default=None, ge=0)
    safety_stock_quantity: int | None = Field(default=None, ge=0)
    reorder_threshold: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class FacilityMedicineResponse(ORMBaseSchema):
    """Serialized facility-medicine link response."""

    id: int
    facility_id: int
    medicine_id: int
    lead_time_days: int | None
    safety_stock_quantity: int | None
    reorder_threshold: int | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
