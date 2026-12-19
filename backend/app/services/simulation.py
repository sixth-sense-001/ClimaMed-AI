"""Centralized illustrative simulation engine for the ClimaMed AI prototype.

IMPORTANT — ILLUSTRATIVE MODEL, NOT A VALIDATED FORECAST
--------------------------------------------------------
Disease projection uses the transparent formula::

    P_next = P_prev * (1 + alpha*R + beta*T + gamma*H)

where R/T/H are normalized climate anomalies derived from scenario parameters,
and alpha/beta/gamma are configurable illustrative coefficients. This is NOT an
epidemiologically validated model and outputs must be labelled simulated.

Medicine demand:  D_i = P * E_i * A_i * U_i
    (projected cases x eligibility x allocation share x units/course)
    Allocation shares partition the eligible patient pool so alternative ACT
    products never double-count the same patients.
Inventory:        closing = opening + receipts - fulfilled - expired (FEFO)
"""

import math
from datetime import date, timedelta
from statistics import mean, pstdev

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.climate import ClimateObservation
from app.models.disease import DiseaseObservation
from app.models.enums import DeliveryStatus
from app.models.facility import Facility
from app.models.inventory import DeliveryItem, InventoryBatch
from app.models.medicine import FacilityMedicine, Medicine
from app.models.simulation import SimulationRun, SimulationScenario
from app.schemas.simulation import SimulationParams
from app.services.common import get_or_404

DEMO_DISCLAIMER = (
    "DEMONSTRATION MODE — Outputs are generated using synthetic data and "
    "illustrative mathematical assumptions. They are not validated clinical "
    "or operational forecasts."
)

# Fallback climate baselines when a facility lacks sufficient history.
DEFAULT_CLIMATE = {
    "rainfall_mm": (80.0, 40.0),
    "mean_temperature_c": (24.0, 3.0),
    "relative_humidity_pct": (70.0, 10.0),
}
MIN_CLIMATE_OBS = 3


def _month_add(d: date, months: int) -> date:
    """Return the first day of the month `months` after d's month."""
    m = d.month - 1 + months
    y = d.year + m // 12
    return date(y, m % 12 + 1, 1)


def _month_end(d: date) -> date:
    return _month_add(d, 1) - timedelta(days=1)


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _stats(values: list[float]) -> tuple[float, float]:
    if not values:
        return 0.0, 1.0
    avg = mean(values)
    std = pstdev(values) if len(values) > 1 else 0.0
    return avg, max(std, 1e-6)


# ---------------------------------------------------------------------------
# Scenario helpers
# ---------------------------------------------------------------------------

def get_or_create_default_scenario(db: Session) -> SimulationScenario:
    """Return the default scenario, creating it on first use."""
    scenario = db.scalars(
        select(SimulationScenario).where(SimulationScenario.is_default.is_(True))
    ).first()
    if scenario is not None:
        return scenario
    scenario = SimulationScenario(
        name="Baseline Demo Scenario",
        description="Default illustrative parameters for the simulation prototype.",
        params=SimulationParams().model_dump(mode="json"),
        is_default=True,
    )
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return scenario


def list_scenarios(db: Session) -> list[SimulationScenario]:
    return list(
        db.scalars(
            select(SimulationScenario)
            .where(SimulationScenario.is_active.is_(True))
            .order_by(SimulationScenario.id)
        ).all()
    )


def create_scenario(
    db: Session, name: str, description: str | None, params: SimulationParams,
    is_default: bool,
) -> SimulationScenario:
    if is_default:
        for existing in db.scalars(
            select(SimulationScenario).where(SimulationScenario.is_default.is_(True))
        ).all():
            existing.is_default = False
    scenario = SimulationScenario(
        name=name,
        description=description,
        params=params.model_dump(mode="json"),
        is_default=is_default,
    )
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    return scenario


def update_scenario(
    db: Session, scenario_id: int, payload: dict
) -> SimulationScenario:
    scenario = get_or_404(db, SimulationScenario, scenario_id, "SimulationScenario")
    if payload.get("is_default"):
        for existing in db.scalars(
            select(SimulationScenario).where(SimulationScenario.is_default.is_(True))
        ).all():
            if existing.id != scenario.id:
                existing.is_default = False
    for field, value in payload.items():
        setattr(scenario, field, value)
    db.commit()
    db.refresh(scenario)
    return scenario


def delete_scenario(db: Session, scenario_id: int) -> None:
    scenario = get_or_404(db, SimulationScenario, scenario_id, "SimulationScenario")
    db.delete(scenario)
    db.commit()


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

def _load_history(db: Session, facility_id: int):
    disease_rows = db.scalars(
        select(DiseaseObservation)
        .where(DiseaseObservation.facility_id == facility_id)
        .order_by(DiseaseObservation.period_start)
    ).all()
    climate_rows = db.scalars(
        select(ClimateObservation)
        .where(ClimateObservation.facility_id == facility_id)
        .order_by(ClimateObservation.observed_on)
    ).all()
    return disease_rows, climate_rows


def _disease_monthly_history(disease_rows) -> list[dict]:
    """Aggregate reported cases by calendar month of period_start."""
    buckets: dict[date, float] = {}
    for obs in disease_rows:
        key = date(obs.period_start.year, obs.period_start.month, 1)
        buckets[key] = buckets.get(key, 0.0) + obs.reported_cases
    return [
        {"month": k.isoformat(), "reported_cases": round(v, 1)}
        for k, v in sorted(buckets.items())
    ]


def _climate_baseline(climate_rows):
    """Trailing-12-month means/stds plus per-calendar-month seasonal factors."""
    recent = climate_rows[-12:]
    baseline = {}
    for field, default in DEFAULT_CLIMATE.items():
        values = [getattr(o, field) for o in recent if getattr(o, field) is not None]
        if len(values) >= MIN_CLIMATE_OBS:
            avg, std = _stats([float(v) for v in values])
            baseline[field] = {"mean": avg, "std": std}
        else:
            avg, std = default
            baseline[field] = {"mean": avg, "std": std}

    # Seasonal factor per calendar month from up to 24 months of history.
    seasonal: dict[int, float] = {}
    rain_values = [
        (o.observed_on.month, float(o.rainfall_mm))
        for o in climate_rows[-24:]
        if o.rainfall_mm is not None
    ]
    if len(rain_values) >= MIN_CLIMATE_OBS:
        overall = mean(v for _, v in rain_values)
        for m in range(1, 13):
            vals = [v for mm, v in rain_values if mm == m]
            if vals and overall > 0:
                seasonal[m] = _clamp(mean(vals) / overall, 0.4, 2.5)
    return baseline, seasonal


def _project_climate(params: SimulationParams, baseline, seasonal, anchor: date,
                     horizon: int) -> list[dict]:
    rows = []
    rain_b = baseline["rainfall_mm"]
    temp_b = baseline["mean_temperature_c"]
    hum_b = baseline["relative_humidity_pct"]
    for t in range(1, horizon + 1):
        month_date = _month_add(anchor, t)
        m = month_date.month
        factor = seasonal.get(m, 1.0)
        rain = rain_b["mean"] * params.rainfall_multiplier * factor
        temp = temp_b["mean"] + params.temperature_anomaly_c
        hum = _clamp(hum_b["mean"] + params.humidity_delta_pct, 5.0, 100.0)
        rows.append({
            "month": month_date.isoformat(),
            "rainfall_mm": round(rain, 1),
            "temperature_c": round(temp, 1),
            "humidity_pct": round(hum, 1),
            "rainfall_anomaly": round((rain - rain_b["mean"]) / max(rain_b["std"], 1e-6), 3),
            "temperature_anomaly": round((temp - temp_b["mean"]) / max(temp_b["std"], 1e-6), 3),
            "humidity_anomaly": round((hum - hum_b["mean"]) / max(hum_b["std"], 1e-6), 3),
        })
    return rows


def _project_disease(params: SimulationParams, climate_projection: list[dict],
                     disease_rows, anchor: date) -> tuple[list[dict], float]:
    """Iterate P_next = P_prev * (1 + aR + bT + gH) with illustrative band."""
    recent_cases = [
        o.reported_cases for o in disease_rows[-6:]
        if o.period_start >= anchor - timedelta(days=400)
    ]
    if params.baseline_cases is not None:
        baseline_cases = params.baseline_cases
    elif recent_cases:
        baseline_cases = mean(recent_cases)
    elif disease_rows:
        baseline_cases = mean(o.reported_cases for o in disease_rows)
    else:
        baseline_cases = 100.0

    prev = float(baseline_cases)
    rows = []
    u = params.uncertainty_pct / 100.0
    for t, clim in enumerate(climate_projection, start=1):
        c_rain = params.alpha_rainfall * clim["rainfall_anomaly"]
        c_temp = params.beta_temperature * clim["temperature_anomaly"]
        c_hum = params.gamma_humidity * clim["humidity_anomaly"]
        raw_factor = 1.0 + c_rain + c_temp + c_hum
        factor = _clamp(raw_factor, 0.5, 1.8)
        if params.compounding:
            prev = prev * factor
        else:
            prev = baseline_cases * factor
        half_width = prev * u * (0.5 + 0.5 * t)
        rows.append({
            "month": clim["month"],
            "projected_cases": round(prev, 1),
            "lower_bound": round(max(0.0, prev - half_width), 1),
            "upper_bound": round(prev + half_width, 1),
            "climate_factor": round(factor, 4),
            "raw_factor": round(raw_factor, 4),
            "factor_was_clamped": raw_factor != factor,
            "climate_contributions": {
                "rainfall": round(c_rain, 4),
                "temperature": round(c_temp, 4),
                "humidity": round(c_hum, 4),
            },
            "is_projection": True,
        })
    return rows, round(baseline_cases, 1)


def _medicine_assumption(params: SimulationParams, fm_id: int):
    """Return (eligibility, units_per_course, allocation_share|None)."""
    override = params.medicine_assumptions.get(str(fm_id))
    if override is None:
        return (
            params.treatment_eligibility,
            params.units_per_course,
            None,
        )
    return (
        override.treatment_eligibility,
        override.units_per_course,
        override.allocation_share,
    )


def _resolve_allocation_shares(links, params: SimulationParams) -> dict[int, float]:
    """Resolve per-link allocation shares that partition the eligible pool.

    Rules (all shares are fractions of the eligible patient pool):
    - No explicit shares -> equal split across all links (1/n each).
    - Explicit shares are honoured; links without an explicit share split the
      remaining pool (1 - sum(explicit)) equally.
    - Explicit shares summing to more than 1.0 are rejected upstream by the
      SimulationParams validator; this function re-checks defensively because
      params may also arrive via params_override merges.
    """
    n = len(links)
    if n == 0:
        return {}
    explicit: dict[int, float] = {}
    for fm in links:
        _, _, share = _medicine_assumption(params, fm.id)
        if share is not None:
            explicit[fm.id] = share
    if not explicit:
        return {fm.id: 1.0 / n for fm in links}
    total_explicit = sum(explicit.values())
    if total_explicit > 1.0 + 1e-9:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Allocation shares sum to {total_explicit:.4f} > 1.0 — "
                "shares must not exceed the eligible population."
            ),
        )
    remainder = max(0.0, 1.0 - total_explicit)
    unset = [fm.id for fm in links if fm.id not in explicit]
    auto_share = remainder / len(unset) if unset else 0.0
    shares = dict(explicit)
    for fm_id in unset:
        shares[fm_id] = auto_share
    return shares


def _project_demand(params: SimulationParams, disease_projection: list[dict],
                    links) -> tuple[list[dict], list[dict]]:
    """D_i = P * E_i * A_i * U_i per facility-medicine.

    Returns (per_medicine, totals). Allocation shares partition the eligible
    patient pool so products never double-count cases.
    """
    shares = _resolve_allocation_shares(links, params)
    per_medicine = []
    totals = [{"month": r["month"], "projected_cases": r["projected_cases"],
               "total_units": 0} for r in disease_projection]
    for fm in links:
        elig, units, _ = _medicine_assumption(params, fm.id)
        share = shares[fm.id]
        monthly = []
        total_units = 0.0
        for i, proj in enumerate(disease_projection):
            eligible_cases = proj["projected_cases"] * elig * share
            demand = eligible_cases * units
            monthly.append({
                "month": proj["month"],
                "projected_cases": proj["projected_cases"],
                "eligible_cases": round(eligible_cases, 1),
                "demand_units": round(demand, 1),
            })
            totals[i]["total_units"] += round(demand, 1)
            total_units += demand
        per_medicine.append({
            "facility_medicine_id": fm.id,
            "medicine_id": fm.medicine_id,
            "product_code": fm.medicine.product_code,
            "generic_name": fm.medicine.generic_name,
            "inventory_unit": fm.medicine.inventory_unit,
            "treatment_eligibility": elig,
            "units_per_course": units,
            "allocation_share": round(share, 4),
            "monthly_demand": monthly,
            "total_demand_units": round(total_units, 1),
        })
    for row in totals:
        row["total_units"] = round(row["total_units"], 1)
    return per_medicine, totals


def _fefo_monthly_projection(fm, batches, demand_monthly, horizon_start: date,
                             params: SimulationParams) -> dict:
    """Simulate month-by-month FEFO consumption for one facility-medicine.

    batches: ORM InventoryBatch rows for this link.
    demand_monthly: list of {month (ISO), demand_units}.
    """
    # Build mutable batch ledger; FEFO order = earliest expiry first.
    ledger = [
        {
            "id": b.id,
            "batch_number": b.batch_number,
            "expiry_date": b.expiry_date,
            "received_date": b.received_date,
            "remaining": b.quantity_remaining,
            "virtual": False,
        }
        for b in sorted(batches, key=lambda b: (b.expiry_date, b.id))
    ]

    # Scenario inventory adjustments become a virtual batch expiring late.
    adj = next(
        (a.delta_units for a in params.inventory_adjustments
         if a.facility_medicine_id == fm.id),
        0,
    )
    if adj > 0:
        ledger.append({
            "id": None,
            "batch_number": "SCENARIO-ADJUSTMENT",
            "expiry_date": horizon_start + timedelta(days=365),
            "received_date": horizon_start,
            "remaining": adj,
            "virtual": True,
        })
    elif adj < 0:
            # Reduce earliest-expiry batches first.
            to_remove = -adj
            for b in ledger:
                if to_remove <= 0:
                    break
                take = min(b["remaining"], to_remove)
                b["remaining"] -= take
                to_remove -= take

    # Scenario incoming deliveries become virtual batches.
    incoming_by_month: dict[int, list[dict]] = {}
    for d in params.incoming_deliveries:
        if d.facility_medicine_id == fm.id:
            incoming_by_month.setdefault(d.month_offset, []).append({
                "id": None,
                "batch_number": "SCENARIO-INCOMING",
                "expiry_date": horizon_start + timedelta(days=540),
                "received_date": horizon_start,
                "remaining": d.quantity,
                "virtual": True,
            })

    # NOTE: persisted PENDING deliveries are NOT counted as stock — they are
    # on order only. Only scenario `incoming_deliveries` overrides (explicitly
    # labelled) and recorded InventoryBatch rows supply stock. Pending order
    # quantities are reported separately as informational "on order" units.
    pending_on_order = sum(
        item.quantity_ordered - item.quantity_received
        for item, delivery in _pending_delivery_items(fm)
    )

    safety_target = params.safety_stock_months * (
        mean([d["demand_units"] for d in demand_monthly])
        if demand_monthly else 0.0
    )
    expiry_cutoff = date.today() + timedelta(days=params.expiry_warning_days)

    # Expiry convention: a batch remains usable through the end of its expiry
    # month; it is written off at the start of the first month whose first day
    # is after its expiry_date (expiry_date < month_start).
    opening = sum(b["remaining"] for b in ledger)
    monthly = []
    expiry_events = []
    expiry_alerts = []
    for t, d in enumerate(demand_monthly, start=1):
        month_start = _month_add(horizon_start, t - 1)

        # 1) Write off batches whose expiry_date precedes this month.
        expired = 0.0
        for b in ledger:
            if b["remaining"] > 0 and b["expiry_date"] < month_start:
                expired += b["remaining"]
                expiry_events.append({
                    "month": d["month"],
                    "batch_id": b["id"],
                    "batch_number": b["batch_number"],
                    "expiry_date": b["expiry_date"].isoformat(),
                    "quantity": round(b["remaining"], 1),
                })
                b["remaining"] = 0.0

        # 2) Incoming stock lands at the start of the month.
        incoming = 0.0
        for nb in incoming_by_month.get(t, []):
            nb = dict(nb)
            nb["expiry_date"] = _month_end(_month_add(nb["received_date"], 18))
            ledger.append(nb)
            incoming += nb["remaining"]
        ledger.sort(key=lambda b: (b["expiry_date"], b["id"] or 0))

        # 3) FEFO consumption of this month's demand (earliest expiry first).
        need = d["demand_units"]
        fulfilled = 0.0
        unmet = 0.0
        for b in ledger:
            if need <= 0:
                break
            if b["expiry_date"] < month_start or b["remaining"] <= 0:
                continue
            take = min(b["remaining"], need)
            b["remaining"] -= take
            need -= take
            fulfilled += take
        if need > 0:
            unmet = need

        end_stock = sum(b["remaining"] for b in ledger)
        # Conservation check: end = opening + incoming - expired - fulfilled.
        assert abs(
            end_stock - (opening + incoming - expired - fulfilled)
        ) < 0.01, "inventory conservation violated"
        monthly.append({
            "month": d["month"],
            "opening_stock": round(opening, 1),
            "incoming_units": round(incoming, 1),
            "expired_units": round(expired, 1),
            "demand_units": d["demand_units"],
            "fulfilled_units": round(fulfilled, 1),
            "unmet_units": round(unmet, 1),
            "end_stock": round(end_stock, 1),
        })
        opening = end_stock

    # Expiry-risk scan on remaining (non-virtual) batches.
    for b in ledger:
        if b["virtual"] or b["remaining"] <= 0:
            continue
        if b["expiry_date"] <= expiry_cutoff:
            expiry_alerts.append({
                "batch_id": b["id"],
                "batch_number": b["batch_number"],
                "expiry_date": b["expiry_date"].isoformat(),
                "quantity_at_risk": round(b["remaining"], 1),
            })

    fefo_order = [
        {
            "batch_id": b["id"],
            "batch_number": b["batch_number"],
            "expiry_date": b["expiry_date"].isoformat(),
            "quantity_remaining": round(b["remaining"], 1),
            "is_virtual": b["virtual"],
        }
        for b in ledger if b["remaining"] > 0
    ]

    return {
        "fefo_order": fefo_order,
        "monthly": monthly,
        "expiry_events": expiry_events,
        "expiry_alerts": expiry_alerts,
        "pending_on_order_units": round(float(pending_on_order), 1),
        "expiry_convention": (
            "A batch is usable through the end of its expiry month and is "
            "written off at the start of the first month beginning after its "
            "expiry_date."
        ),
        "final_stock": monthly[-1]["end_stock"] if monthly else 0.0,
        "safety_stock_target": round(safety_target, 1),
        "avg_monthly_demand": round(
            mean([d["demand_units"] for d in demand_monthly])
            if demand_monthly else 0.0, 1
        ),
    }


def _pending_delivery_items(fm):
    "`fm` must have delivery_items -> delivery loaded; yields (item, delivery)."""
    out = []
    for item in fm.delivery_items:
        if item.delivery.delivery_status == DeliveryStatus.PENDING:
            out.append((item, item.delivery))
    return out


def _rec_base(fm, rec_type, rec_id, severity, title, detail, calculation,
              suggested_quantity, trigger, forecast_period, projected_impact,
              suggested_action) -> dict:
    """Common explainability fields shared by every recommendation."""
    return {
        "id": rec_id,
        "type": rec_type,
        "severity": severity,
        "title": title,
        "detail": detail,
        "calculation": calculation,
        "suggested_quantity": suggested_quantity,
        "facility_medicine_id": fm.id,
        "facility_name": getattr(
            getattr(fm, "facility", None), "name", None
        ),
        "product_code": fm.medicine.product_code,
        "medicine_name": fm.medicine.generic_name,
        "inventory_unit": fm.medicine.inventory_unit,
        "trigger": trigger,
        "forecast_period": forecast_period,
        "projected_impact": projected_impact,
        "suggested_action": suggested_action,
        "status": "pending_review",
    }


def _build_recommendations(fm, projection: dict, demand_monthly,
                           horizon_months: int) -> list[dict]:
    """Build explainable advisories; warnings and actions are separate types.

    STOCKOUT_WARNING / LOW_SAFETY_STOCK / EXPIRY_RISK / EXCESS_STOCK are
    warnings; REPLENISH is the suggested action with an order quantity.
    All are simulation decisions for human review — never purchase orders.
    """
    recs = []
    fm_id = fm.id
    code = fm.medicine.product_code
    unit = fm.medicine.inventory_unit
    monthly = projection["monthly"]
    avg_demand = projection["avg_monthly_demand"]
    safety_target = projection["safety_stock_target"]
    period = (
        f"{monthly[0]['month']}..{monthly[-1]['month']}"
        if monthly else f"next {horizon_months} month(s)"
    )

    stockout_months = [m for m in monthly if m["unmet_units"] > 0]
    if stockout_months:
        first = stockout_months[0]
        total_unmet = sum(m["unmet_units"] for m in stockout_months)
        first_month = first["month"]
        # Suggested qty: restore end-of-horizon stock to the safety target.
        shortfall_to_target = max(
            0.0, safety_target - projection["final_stock"]
        )
        suggested = int(math.ceil(shortfall_to_target)) or int(
            math.ceil(first["unmet_units"])
        )
        # Warning: the projected stock-out event itself.
        recs.append(_rec_base(
            fm, "STOCKOUT_WARNING", f"stockout-warn-fm{fm_id}", "high",
            f"{code} projected stock-out",
            (
                f"FEFO projection shows unmet demand in "
                f"{len(stockout_months)} month(s) starting {first_month}; "
                f"total unmet {round(total_unmet, 1)} {unit} over the horizon."
            ),
            (
                f"unmet_units = max(0, demand_units - fulfilled_units); "
                f"first unmet month {first_month} = {first['unmet_units']} {unit}"
            ),
            0,
            "projected_stock_out",
            period,
            f"{round(total_unmet, 1)} {unit} of forecast demand cannot be filled",
            "Review and arrange supply before the first stock-out month",
        ))
        # Action: replenishment suggestion.
        recs.append(_rec_base(
            fm, "REPLENISH", f"replenish-fm{fm_id}", "high",
            f"Replenish {code} before projected stock-out",
            (
                f"Suggested order of {suggested} {unit} restores "
                f"end-of-horizon stock to the safety target "
                f"{safety_target} {unit}."
            ),
            (
                f"suggested_qty = ceil(safety_target - projected_end_stock) = "
                f"ceil({safety_target} - {projection['final_stock']}) = {suggested}"
            ),
            suggested,
            "projected_stock_out",
            period,
            f"avoids ~{round(total_unmet, 1)} {unit} unmet demand if received in time",
            f"Order/transfer approximately {suggested} {unit} of {code}",
        ))
    elif projection["final_stock"] < safety_target:
        suggested = int(math.ceil(safety_target - projection["final_stock"]))
        recs.append(_rec_base(
            fm, "LOW_SAFETY_STOCK", f"safety-fm{fm_id}", "medium",
            f"{code} projected to fall below safety stock",
            (
                f"End-of-horizon stock {projection['final_stock']} {unit} is "
                f"below the safety target {safety_target} {unit}."
            ),
            (
                f"safety_target = safety_stock_months x avg_monthly_demand = "
                f"{safety_target}; projected_end = {projection['final_stock']}"
            ),
            suggested,
            "below_safety_stock",
            period,
            f"stock falls {round(safety_target - projection['final_stock'], 1)} {unit} under target",
            f"Consider topping up {suggested} {unit} of {code}",
        ))

    for alert in projection["expiry_alerts"]:
        recs.append(_rec_base(
            fm, "EXPIRY_RISK", f"expiry-b{alert['batch_id']}", "medium",
            f"{code} batch {alert['batch_number']} nearing expiry",
            (
                f"Batch expires {alert['expiry_date']} with "
                f"{alert['quantity_at_risk']} {unit} still on hand."
            ),
            (
                "expiry_alert = batch.expiry_date <= today + "
                "expiry_warning_days and remaining > 0"
            ),
            0,
            "batch_expiry_risk",
            f"expires {alert['expiry_date']}",
            f"{alert['quantity_at_risk']} {unit} at risk of write-off",
            "Prioritise FEFO dispensing or plan return/disposal",
        ))

    return recs


def run_simulation(
    db: Session,
    facility_id: int,
    params: SimulationParams,
    horizon_months: int,
) -> dict:
    """Execute the full illustrative simulation and return engine results."""
    facility = get_or_404(db, Facility, facility_id, "Facility")

    disease_rows, climate_rows = _load_history(db, facility_id)
    links = list(
        db.scalars(
            select(FacilityMedicine)
            .where(
                FacilityMedicine.facility_id == facility_id,
                FacilityMedicine.is_active.is_(True),
            )
            .options(
                selectinload(FacilityMedicine.medicine),
                selectinload(FacilityMedicine.delivery_items).selectinload(
                    DeliveryItem.delivery
                ),
            )
            .order_by(FacilityMedicine.id)
        ).all()
    )
    fm_ids = [fm.id for fm in links]
    batches_by_fm: dict[int, list[InventoryBatch]] = {i: [] for i in fm_ids}
    if fm_ids:
        for b in db.scalars(
            select(InventoryBatch)
            .where(InventoryBatch.facility_medicine_id.in_(fm_ids))
            .order_by(InventoryBatch.expiry_date, InventoryBatch.id)
        ).all():
            batches_by_fm[b.facility_medicine_id].append(b)

    # Anchor = last observed month; month t projects _month_add(anchor, t).
    anchors = [o.period_start for o in disease_rows] + [
        o.observed_on for o in climate_rows
    ]
    anchor = max(anchors) if anchors else date(
        date.today().year, date.today().month, 1
    )

    baseline, seasonal = _climate_baseline(climate_rows)
    climate_projection = _project_climate(params, baseline, seasonal, anchor,
                                          horizon_months)
    disease_projection, baseline_cases = _project_disease(
        params, climate_projection, disease_rows, anchor
    )
    demand_per_medicine, demand_totals = _project_demand(
        params, disease_projection, links
    )

    # Inventory projection per link.
    inventory_rows = []
    all_recommendations = []
    for fm in links:
        demand_monthly = next(
            m["monthly_demand"] for m in demand_per_medicine
            if m["facility_medicine_id"] == fm.id
        )
        projection = _fefo_monthly_projection(
            fm, batches_by_fm[fm.id], demand_monthly, anchor, params
        )
        current_stock = sum(b.quantity_remaining for b in batches_by_fm[fm.id])
        recs = _build_recommendations(
            fm, projection, demand_monthly, horizon_months
        )
        # Excess-stock advisory.
        avg = projection["avg_monthly_demand"]
        excess_threshold = params.excess_coverage_months * avg
        if avg > 0 and projection["final_stock"] > excess_threshold:
            excess_qty = projection["final_stock"] - excess_threshold
            recs.append(_rec_base(
                fm, "EXCESS_STOCK", f"excess-fm{fm.id}", "low",
                f"{fm.medicine.product_code} projected excess stock",
                (
                    f"End-of-horizon stock {projection['final_stock']} "
                    f"{fm.medicine.inventory_unit} exceeds "
                    f"{params.excess_coverage_months} months of coverage "
                    f"(threshold {round(excess_threshold, 1)})."
                ),
                (
                    f"excess_threshold = {params.excess_coverage_months} x "
                    f"avg_monthly_demand({avg}) = {round(excess_threshold, 1)}; "
                    f"excess = {projection['final_stock']} - "
                    f"{round(excess_threshold, 1)} = {round(excess_qty, 1)}"
                ),
                int(math.ceil(excess_qty)),
                "excess_coverage",
                (
                    f"{demand_monthly[0]['month']}..{demand_monthly[-1]['month']}"
                    if demand_monthly else f"next {horizon_months} month(s)"
                ),
                f"~{round(excess_qty, 1)} {fm.medicine.inventory_unit} surplus at horizon end",
                "Review demand before reordering; consider redistribution",
            ))
        for r in recs:
            r["facility_name"] = facility.name
        all_recommendations.extend(recs)
        inventory_rows.append({
            "facility_medicine_id": fm.id,
            "medicine_id": fm.medicine_id,
            "product_code": fm.medicine.product_code,
            "generic_name": fm.medicine.generic_name,
            "inventory_unit": fm.medicine.inventory_unit,
            "current_stock": current_stock,
            "safety_stock_target": projection["safety_stock_target"],
            "avg_monthly_demand": projection["avg_monthly_demand"],
            "final_projected_stock": projection["final_stock"],
            "fefo_order": projection["fefo_order"],
            "monthly_projection": projection["monthly"],
            "expiry_events": projection["expiry_events"],
            "expiry_alerts": projection["expiry_alerts"],
            "pending_on_order_units": projection["pending_on_order_units"],
            "expiry_convention": projection["expiry_convention"],
            "stockout_months": [
                m["month"] for m in projection["monthly"]
                if m["unmet_units"] > 0
            ],
        })

    total_projected_cases = round(
        sum(r["projected_cases"] for r in disease_projection), 1
    )
    total_demand_units = round(
        sum(r["total_units"] for r in demand_totals), 1
    )
    total_current_stock = sum(r["current_stock"] for r in inventory_rows)

    alerts = {
        "stockout_count": sum(
            len(r["stockout_months"]) for r in inventory_rows
        ),
        "expiry_count": sum(
            len(r["expiry_alerts"]) for r in inventory_rows
        ),
        "recommendation_count": len(all_recommendations),
    }

    return {
        "is_simulated": True,
        "disclaimer": DEMO_DISCLAIMER,
        "facility": {
            "id": facility.id,
            "name": facility.name,
            "facility_code": facility.facility_code,
        },
        "horizon_months": horizon_months,
        "projection_start_month": anchor.isoformat(),
        "parameters": params.model_dump(mode="json"),
        "derived_baselines": {
            "baseline_cases": baseline_cases,
            "climate_baseline": {
                k: {"mean": round(v["mean"], 3), "std": round(v["std"], 3)}
                for k, v in baseline.items()
            },
            "climate_observations_used": len(climate_rows[-12:]),
            "disease_observations_used": len(disease_rows),
        },
        "formulas": {
            "disease": "P_next = P_prev * (1 + alpha*R + beta*T + gamma*H), "
                       "clamped to [0.5, 1.8]; R/T/H are z-score anomalies vs "
                       "the trailing-12-month climate baseline",
            "demand": "D_i = P * E_i * A_i * U_i (cases x eligibility x "
                      "allocation share x units/course; shares partition "
                      "the eligible pool)",
            "inventory": "closing = opening + receipts - fulfilled - expired "
                         "(FEFO, monthly)",
        },
        "projection_notes": [
            "Climate anomalies are z-scores: (value - trailing-12m mean) / "
            "trailing-12m std per facility climate history.",
            "The monthly climate factor is clamped to [0.5, 1.8] to bound "
            "illustrative extremes; 'raw_factor' shows the unclamped value.",
            "compounding=True chains P_prev month-over-month; False re-bases "
            "each month on the baseline cases.",
            "Uncertainty bounds are an illustrative scenario range "
            "(uncertainty_pct widening with horizon), NOT a statistical "
            "confidence interval.",
            "Coefficients alpha/beta/gamma are configurable illustrative "
            "parameters, not validated epidemiological estimates.",
        ],
        "disease_history_monthly": _disease_monthly_history(disease_rows)[-24:],
        "climate_projection": climate_projection,
        "disease_projection": disease_projection,
        "demand": {
            "per_medicine": demand_per_medicine,
            "totals": demand_totals,
        },
        "inventory": inventory_rows,
        "kpis": {
            "total_projected_cases": total_projected_cases,
            "total_estimated_demand_units": total_demand_units,
            "current_total_stock_units": total_current_stock,
            "stockout_alerts": alerts["stockout_count"],
            "expiry_alerts": alerts["expiry_count"],
            "open_recommendations": alerts["recommendation_count"],
        },
        "recommendations": all_recommendations,
    }


def execute_run(
    db: Session,
    facility_id: int,
    scenario_id: int | None,
    params_override: SimulationParams | None,
    horizon_months: int,
) -> SimulationRun:
    """Resolve scenario, run engine, persist SimulationRun, return it."""
    if scenario_id is not None:
        scenario = get_or_404(db, SimulationScenario, scenario_id, "SimulationScenario")
    else:
        scenario = get_or_create_default_scenario(db)

    base_params = SimulationParams.model_validate(scenario.params or {})
    if params_override is not None:
        merged = base_params.model_dump()
        merged.update(params_override.model_dump(exclude_unset=True))
        try:
            params = SimulationParams.model_validate(merged)
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid merged simulation parameters: {exc}",
            ) from exc
    else:
        params = base_params

    results = run_simulation(db, facility_id, params, horizon_months)
    results["scenario"] = {
        "id": scenario.id,
        "name": scenario.name,
        "is_default": scenario.is_default,
    }

    run = SimulationRun(
        scenario_id=scenario.id,
        facility_id=facility_id,
        horizon_months=horizon_months,
        results=results,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def list_runs(db: Session, facility_id: int | None = None,
              limit: int = 20) -> list[SimulationRun]:
    stmt = select(SimulationRun).order_by(SimulationRun.id.desc()).limit(limit)
    if facility_id is not None:
        stmt = stmt.where(SimulationRun.facility_id == facility_id)
    return list(db.scalars(stmt).all())


def get_run(db: Session, run_id: int) -> SimulationRun:
    return get_or_404(db, SimulationRun, run_id, "SimulationRun")


def reset_demo(db: Session, facility_id: int, horizon_months: int = 3) -> SimulationRun:
    """Restore the demonstration baseline for a facility.

    Deletes all persisted simulation runs for the facility plus any
    non-default scenarios left without runs, then executes a fresh run on the
    default scenario. Seeded facility, medicine, inventory, batch and
    observation data is never modified, so the demo can always be restored.
    """
    facility = get_or_404(db, Facility, facility_id, "Facility")

    for run in db.scalars(
        select(SimulationRun).where(SimulationRun.facility_id == facility_id)
    ):
        db.delete(run)
    db.flush()

    for scenario in db.scalars(
        select(SimulationScenario).where(
            SimulationScenario.is_default.is_(False)
        )
    ):
        still_used = db.scalar(
            select(SimulationRun.id)
            .where(SimulationRun.scenario_id == scenario.id)
            .limit(1)
        )
        if still_used is None:
            db.delete(scenario)
    db.commit()

    return execute_run(
        db,
        facility_id=facility.id,
        scenario_id=None,
        params_override=None,
        horizon_months=horizon_months,
    )


def update_recommendation_status(
    db: Session, run_id: int, recommendation_id: str, status: str
) -> SimulationRun:
    run = get_run(db, run_id)
    results = dict(run.results)
    recs = [dict(r) for r in results.get("recommendations", [])]
    for rec in recs:
        if rec.get("id") == recommendation_id:
            rec["status"] = status
            break
    else:
        from fastapi import HTTPException, status as http_status
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"Recommendation '{recommendation_id}' not found in run {run_id}.",
        )
    results["recommendations"] = recs
    run.results = results
    db.commit()
    db.refresh(run)
    return run
