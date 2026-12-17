"""Pydantic schemas for simulation scenarios and runs."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMBaseSchema


class MedicineAssumption(BaseModel):
    """Per-medicine illustrative demand assumptions (demo mode only).

    ``allocation_share`` is the fraction (0..1) of the eligible patient pool
    assigned to this product. ``None`` means "auto": the engine distributes the
    unallocated remainder equally across medicines without an explicit share.
    Explicit shares across all configured medicines must never exceed 1.0 —
    the engine rejects runs that would over-allocate the eligible population.
    """

    treatment_eligibility: float = Field(default=0.6, ge=0.0, le=1.0)
    units_per_course: int = Field(default=2, ge=1, le=100)
    allocation_share: float | None = Field(default=None, ge=0.0, le=1.0)


class IncomingDeliveryOverride(BaseModel):
    """Illustrative incoming delivery applied during projection."""

    facility_medicine_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    month_offset: int = Field(default=1, ge=1, le=12)


class InventoryAdjustment(BaseModel):
    """Illustrative on-hand stock adjustment for a facility-medicine link."""

    facility_medicine_id: int = Field(gt=0)
    delta_units: int


class SimulationParams(BaseModel):
    """Illustrative simulation inputs.

    Every parameter is a transparent, configurable demonstration assumption —
    NOT a validated epidemiological, clinical, or operational parameter.
    """

    # Climate scenario drivers
    rainfall_multiplier: float = Field(default=1.0, ge=0.0, le=3.0)
    temperature_anomaly_c: float = Field(default=0.0, ge=-10.0, le=10.0)
    humidity_delta_pct: float = Field(default=0.0, ge=-50.0, le=50.0)

    # Disease projection coefficients (illustrative formula)
    alpha_rainfall: float = Field(default=0.15, ge=-1.0, le=1.0)
    beta_temperature: float = Field(default=0.05, ge=-1.0, le=1.0)
    gamma_humidity: float = Field(default=0.10, ge=-1.0, le=1.0)
    baseline_cases: float | None = Field(default=None, ge=0.0)
    compounding: bool = True

    # Medicine demand assumptions
    treatment_eligibility: float = Field(default=0.6, ge=0.0, le=1.0)
    units_per_course: int = Field(default=2, ge=1, le=100)
    medicine_assumptions: dict[str, MedicineAssumption] = Field(
        default_factory=dict
    )

    # Inventory / alerting assumptions
    safety_stock_months: float = Field(default=1.0, ge=0.0, le=12.0)
    excess_coverage_months: float = Field(default=6.0, ge=1.0, le=24.0)
    expiry_warning_days: int = Field(default=90, ge=1, le=730)
    uncertainty_pct: float = Field(default=15.0, ge=0.0, le=100.0)

    # Scenario overrides applied on top of persisted records
    incoming_deliveries: list[IncomingDeliveryOverride] = Field(
        default_factory=list
    )
    inventory_adjustments: list[InventoryAdjustment] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def _allocation_shares_do_not_exceed_population(self):
        """Explicit per-medicine allocation shares must sum to <= 1.0.

        Shares are fractions of the eligible patient pool; allocating more than
        100% would double-count patients across alternative ACT products.
        """
        explicit = [
            a.allocation_share
            for a in self.medicine_assumptions.values()
            if a.allocation_share is not None
        ]
        if explicit and sum(explicit) > 1.0 + 1e-9:
            raise ValueError(
                "medicine_assumptions allocation shares sum to "
                f"{sum(explicit):.4f} > 1.0 — shares must not exceed the "
                "eligible population (would double-count patients)."
            )
        return self


class SimulationScenarioCreate(BaseModel):
    """Request payload for creating a named simulation scenario."""

    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    params: SimulationParams = Field(default_factory=SimulationParams)
    is_default: bool = False


class SimulationScenarioUpdate(BaseModel):
    """Request payload for partially updating a scenario."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    params: SimulationParams | None = None
    is_default: bool | None = None
    is_active: bool | None = None


class SimulationScenarioResponse(ORMBaseSchema):
    """Serialized simulation scenario."""

    id: int
    name: str
    description: str | None
    params: dict[str, Any]
    is_default: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SimulationRunCreate(BaseModel):
    """Request payload to execute and persist a simulation run."""

    facility_id: int = Field(gt=0)
    scenario_id: int | None = Field(default=None, gt=0)
    params_override: SimulationParams | None = None
    horizon_months: int = Field(default=3, ge=1, le=12)


class RecommendationStatusUpdate(BaseModel):
    """Human review decision for a generated recommendation."""

    status: str = Field(pattern="^(pending_review|approved|rejected|deferred)$")


class SimulationRunResponse(ORMBaseSchema):
    """Serialized simulation run including full engine results."""

    id: int
    scenario_id: int
    facility_id: int
    horizon_months: int
    results: dict[str, Any]
    created_at: datetime
    updated_at: datetime
