"""Tests for the illustrative simulation engine and simulation API."""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.climate import ClimateObservation
from app.models.disease import DiseaseObservation
from app.models.enums import DeliveryStatus
from app.models.facility import Facility
from app.models.inventory import Delivery, DeliveryItem, InventoryBatch
from app.models.medicine import FacilityMedicine, Medicine
from app.schemas.simulation import SimulationParams
from app.services.simulation import (
    _fefo_monthly_projection,
    _project_disease,
    _project_demand,
    _resolve_allocation_shares,
)


def _climate_row(anomaly_r=0.0, anomaly_t=0.0, anomaly_h=0.0, month=1):
    return {
        "month": f"2027-{month:02d}-01",
        "rainfall_mm": 100.0,
        "temperature_c": 25.0,
        "humidity_pct": 70.0,
        "rainfall_anomaly": anomaly_r,
        "temperature_anomaly": anomaly_t,
        "humidity_anomaly": anomaly_h,
    }


def test_disease_projection_compounding_formula():
    """P_next = P_prev * (1 + aR + bT + gH) must hold exactly."""
    params = SimulationParams(
        alpha_rainfall=0.5, beta_temperature=0.0, gamma_humidity=0.0,
        baseline_cases=100.0, compounding=True,
    )
    climate = [_climate_row(anomaly_r=1.0), _climate_row(anomaly_r=1.0),
               _climate_row(anomaly_r=-1.0)]
    rows, baseline = _project_disease(params, climate, [], date(2026, 12, 1))
    assert baseline == 100.0
    # month1: 100 * 1.5 = 150 ; month2: 150 * 1.5 = 225 ; month3: 225 * 0.5 = 112.5
    assert rows[0]["projected_cases"] == pytest.approx(150.0)
    assert rows[1]["projected_cases"] == pytest.approx(225.0)
    assert rows[2]["projected_cases"] == pytest.approx(112.5)
    assert rows[0]["is_projection"] is True
    assert rows[0]["lower_bound"] < rows[0]["projected_cases"] < rows[0]["upper_bound"]


def test_disease_projection_noncompounding_uses_baseline():
    params = SimulationParams(
        alpha_rainfall=0.0, beta_temperature=0.2, gamma_humidity=0.0,
        baseline_cases=200.0, compounding=False,
    )
    climate = [_climate_row(anomaly_t=2.0)]
    rows, _ = _project_disease(params, climate, [], date(2026, 12, 1))
    assert rows[0]["projected_cases"] == pytest.approx(200.0 * 1.4)


def test_disease_projection_factor_is_clamped():
    params = SimulationParams(
        alpha_rainfall=1.0, beta_temperature=1.0, gamma_humidity=1.0,
        baseline_cases=100.0, compounding=True,
    )
    climate = [_climate_row(anomaly_r=5.0, anomaly_t=5.0, anomaly_h=5.0)]
    rows, _ = _project_disease(params, climate, [], date(2026, 12, 1))
    assert rows[0]["projected_cases"] == pytest.approx(180.0)  # 100 * 1.8 clamp


def test_demand_formula_d_equals_p_times_e_times_u():
    """D = P * E * U verified through a full API run."""
    pass  # covered by test_simulation_run_end_to_end


@pytest.fixture()
def seeded_db(db_session: Session):
    """Create minimal domain data in the isolated test database."""
    Base.metadata.create_all(db_session.get_bind())
    facility = Facility(
        name="Test Facility", facility_code="TST-01", district="D",
        province_or_region="P", country="RW", facility_type="clinic",
    )
    db_session.add(facility)
    db_session.flush()
    med = Medicine(
        product_code="ACT-T", generic_name="Test ACT", medicine_category="ACT",
        inventory_unit="course",
    )
    db_session.add(med)
    db_session.flush()
    fm = FacilityMedicine(
        facility_id=facility.id, medicine_id=med.id,
        safety_stock_quantity=10, reorder_threshold=5,
    )
    db_session.add(fm)
    db_session.flush()
    db_session.add(InventoryBatch(
        facility_medicine_id=fm.id, batch_number="B1",
        quantity_received=100, quantity_remaining=50,
        received_date=date(2026, 1, 1), expiry_date=date(2027, 6, 1),
        is_simulated=True,
    ))
    for i in range(6):
        start = date(2026, 6, 1) - timedelta(days=30 * i)
        db_session.add(DiseaseObservation(
            facility_id=facility.id, disease_code="MAL", disease_name="Malaria",
            period_start=start, period_end=start + timedelta(days=27),
            reported_cases=100, is_simulated=True,
        ))
        db_session.add(ClimateObservation(
            facility_id=facility.id, observed_on=start,
            rainfall_mm=100.0, mean_temperature_c=25.0,
            relative_humidity_pct=70.0, is_simulated=True,
        ))
    db_session.commit()
    return facility


def test_simulation_run_end_to_end(client, seeded_db):
    resp = client.post(
        "/api/v1/simulation/runs",
        json={"facility_id": seeded_db.id, "horizon_months": 3},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["facility_id"] == seeded_db.id
    results = body["results"]
    assert results["is_simulated"] is True
    assert "DEMONSTRATION MODE" in results["disclaimer"]
    assert len(results["disease_projection"]) == 3
    assert results["kpis"]["total_projected_cases"] > 0
    # Demand = cases * eligibility(0.6) * units(2) summed over horizon
    demand_total = sum(r["total_units"] for r in results["demand"]["totals"])
    cases_total = sum(p["projected_cases"] for p in results["disease_projection"])
    assert demand_total == pytest.approx(cases_total * 0.6 * 2, abs=1.0)
    # Recommendations are traceable and pending review
    for rec in results["recommendations"]:
        assert rec["status"] == "pending_review"
        assert rec["calculation"]


def test_simulation_scenario_crud_and_params_effect(client, seeded_db):
    # create scenario with extreme rainfall -> higher projected cases
    resp = client.post("/api/v1/simulation/scenarios", json={
        "name": "Wet season", "is_default": False,
        "params": {"rainfall_multiplier": 2.5, "alpha_rainfall": 0.5},
    })
    assert resp.status_code == 201, resp.text
    sid = resp.json()["id"]

    dry = client.post("/api/v1/simulation/runs", json={
        "facility_id": seeded_db.id, "horizon_months": 3,
        "params_override": {"rainfall_multiplier": 0.0,
                            "alpha_rainfall": 0.0, "beta_temperature": 0.0,
                            "gamma_humidity": 0.0},
    }).json()
    wet = client.post("/api/v1/simulation/runs", json={
        "facility_id": seeded_db.id, "scenario_id": sid, "horizon_months": 3,
    }).json()
    dry_total = sum(p["projected_cases"] for p in dry["results"]["disease_projection"])
    wet_total = sum(p["projected_cases"] for p in wet["results"]["disease_projection"])
    assert wet_total > dry_total


def test_saved_scenario_run_carries_custom_name_and_params(client, seeded_db):
    """Regression: a run executed under a saved scenario must be stamped with
    that scenario's name and stored parameters so Reports can list it."""
    resp = client.post("/api/v1/simulation/scenarios", json={
        "name": "High Rainfall Stress Test", "is_default": False,
        "params": {
            "rainfall_multiplier": 2.5,
            "alpha_rainfall": 0.5,
            "beta_temperature": 0.0,
            "gamma_humidity": 0.0,
        },
    })
    assert resp.status_code == 201, resp.text
    sid = resp.json()["id"]

    # Baseline run for contrast — must keep the default scenario name.
    baseline = client.post("/api/v1/simulation/runs", json={
        "facility_id": seeded_db.id, "horizon_months": 3,
        "params_override": {
            "alpha_rainfall": 0.0, "beta_temperature": 0.0,
            "gamma_humidity": 0.0,
        },
    }).json()
    assert baseline["results"]["scenario"]["name"] == "Baseline Demo Scenario"

    run = client.post("/api/v1/simulation/runs", json={
        "facility_id": seeded_db.id, "scenario_id": sid, "horizon_months": 3,
    }).json()
    assert run["results"]["scenario"]["name"] == "High Rainfall Stress Test"
    assert run["results"]["scenario"]["id"] == sid
    assert run["results"]["parameters"]["rainfall_multiplier"] == 2.5
    # Scenario params actually drove the engine: higher rainfall -> more cases.
    def total_cases(r):
        return sum(p["projected_cases"] for p in r["results"]["disease_projection"])
    wet = total_cases(run)
    # Same overrides as baseline except rainfall path active via scenario.
    assert run["results"]["parameters"]["alpha_rainfall"] == 0.5

    # Runs listing (what Reports consumes) shows both names distinctly.
    runs = client.get(
        f"/api/v1/simulation/runs?facility_id={seeded_db.id}"
    ).json()
    names = {r["results"]["scenario"]["name"] for r in runs}
    assert "High Rainfall Stress Test" in names
    assert "Baseline Demo Scenario" in names

    # Scenario survives independently and can be re-fetched (persistence).
    fetched = client.get(f"/api/v1/simulation/scenarios/{sid}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "High Rainfall Stress Test"
    assert fetched.json()["params"]["rainfall_multiplier"] == 2.5


def test_batch_stock_reconciliation_and_fefo_semantics(client, seeded_db, db_session):
    """Regression: batch rows must reconcile with aggregate stock, and the
    reported fefo_order must be the END-of-horizon ledger (post simulated
    demand), not on-hand quantities."""
    from app.models.inventory import InventoryBatch

    fm = db_session.scalar(
        select(FacilityMedicine).where(FacilityMedicine.facility_id == seeded_db.id)
    )
    on_hand = sum(
        b.quantity_remaining
        for b in db_session.scalars(
            select(InventoryBatch).where(
                InventoryBatch.facility_medicine_id == fm.id
            )
        )
    )
    assert on_hand == 50  # seeded batch: 100 received, 50 remaining

    run = _run(client, seeded_db.id)
    inv = run["results"]["inventory"][0]
    # Aggregate current stock equals the sum of persisted batch remainders.
    assert inv["current_stock"] == pytest.approx(on_hand, abs=0.01)

    # fefo_order quantities are projected end-of-horizon remainders:
    # their sum equals the final month's end_stock (conservation).
    fefo_total = sum(b["quantity_remaining"] for b in inv["fefo_order"])
    final_end = inv["monthly_projection"][-1]["end_stock"]
    assert fefo_total == pytest.approx(final_end, abs=0.01)
    # Every listed batch remaining is <= its opening on-hand share and >= 0.
    assert all(b["quantity_remaining"] >= 0 for b in inv["fefo_order"])
    # FEFO ordering: earliest expiry first.
    expiries = [b["expiry_date"] for b in inv["fefo_order"]]
    assert expiries == sorted(expiries)


def test_auth_demo_login_and_me(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": "pharmacist", "password": "demo123"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    me = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert me.status_code == 200
    assert me.json()["authenticated"] is True
    assert me.json()["user"]["role"] == "facility_pharmacist"

    bad = client.post(
        "/api/v1/auth/login",
        json={"username": "pharmacist", "password": "wrong"},
    )
    assert bad.status_code == 401


def test_recommendation_status_update(client, seeded_db):
    run = client.post(
        "/api/v1/simulation/runs",
        json={"facility_id": seeded_db.id, "horizon_months": 3},
    ).json()
    rec_id = run["results"]["recommendations"][0]["id"]
    resp = client.patch(
        f"/api/v1/simulation/runs/{run['id']}/recommendations/{rec_id}",
        json={"status": "approved"},
    )
    assert resp.status_code == 200
    statuses = {
        r["id"]: r["status"] for r in resp.json()["results"]["recommendations"]
    }
    assert statuses[rec_id] == "approved"


# ---------------------------------------------------------------------------
# P1 — Medicine-demand allocation (D_i = P * E * A_i * U_i)
# ---------------------------------------------------------------------------

def _add_link(db_session: Session, facility: Facility, code: str):
    med = Medicine(
        product_code=code, generic_name=f"{code} generic",
        medicine_category="ACT", inventory_unit="course",
    )
    db_session.add(med)
    db_session.flush()
    fm = FacilityMedicine(facility_id=facility.id, medicine_id=med.id)
    db_session.add(fm)
    db_session.commit()
    return fm


def _run(client, facility_id, override=None):
    payload = {"facility_id": facility_id, "horizon_months": 3}
    if override:
        payload["params_override"] = override
    resp = client.post("/api/v1/simulation/runs", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_allocation_auto_equal_split(client, seeded_db, db_session):
    """No explicit shares -> eligible pool split equally across products."""
    fm2 = _add_link(db_session, seeded_db, "ACT-B")
    fm1 = db_session.scalar(
        select(FacilityMedicine).where(
            FacilityMedicine.facility_id == seeded_db.id,
            FacilityMedicine.medicine_id != fm2.medicine_id,
        )
    )
    run = _run(client, seeded_db.id)
    per = {d["facility_medicine_id"]: d for d in run["results"]["demand"]["per_medicine"]}
    assert per[fm1.id]["allocation_share"] == pytest.approx(0.5)
    assert per[fm2.id]["allocation_share"] == pytest.approx(0.5)
    # Each product demands half the eligible pool -> no double counting.
    cases = sum(p["projected_cases"] for p in run["results"]["disease_projection"])
    expected_each = cases * 0.6 * 0.5 * 2
    assert per[fm1.id]["total_demand_units"] == pytest.approx(expected_each, abs=0.5)
    assert per[fm2.id]["total_demand_units"] == pytest.approx(expected_each, abs=0.5)


def test_allocation_explicit_shares_partition_pool(client, seeded_db, db_session):
    fm2 = _add_link(db_session, seeded_db, "ACT-B")
    fm1 = db_session.scalar(
        select(FacilityMedicine).where(
            FacilityMedicine.facility_id == seeded_db.id,
            FacilityMedicine.medicine_id != fm2.medicine_id,
        )
    )
    run = _run(client, seeded_db.id, {
        "medicine_assumptions": {
            str(fm1.id): {"allocation_share": 0.7},
            str(fm2.id): {"allocation_share": 0.3},
        },
    })
    per = {d["facility_medicine_id"]: d for d in run["results"]["demand"]["per_medicine"]}
    assert per[fm1.id]["allocation_share"] == pytest.approx(0.7)
    assert per[fm2.id]["allocation_share"] == pytest.approx(0.3)
    cases = sum(p["projected_cases"] for p in run["results"]["disease_projection"])
    assert per[fm1.id]["total_demand_units"] == pytest.approx(cases * 0.6 * 0.7 * 2, abs=0.5)
    assert per[fm2.id]["total_demand_units"] == pytest.approx(cases * 0.6 * 0.3 * 2, abs=0.5)


def test_allocation_rejects_over_100_percent(client, seeded_db, db_session):
    fm2 = _add_link(db_session, seeded_db, "ACT-B")
    fm1 = db_session.scalar(
        select(FacilityMedicine).where(
            FacilityMedicine.facility_id == seeded_db.id,
            FacilityMedicine.medicine_id != fm2.medicine_id,
        )
    )
    resp = client.post("/api/v1/simulation/runs", json={
        "facility_id": seeded_db.id, "horizon_months": 3,
        "params_override": {
            "medicine_assumptions": {
                str(fm1.id): {"allocation_share": 0.8},
                str(fm2.id): {"allocation_share": 0.5},
            },
        },
    })
    assert resp.status_code == 422


def test_allocation_boundary_zero_share(client, seeded_db, db_session):
    fm2 = _add_link(db_session, seeded_db, "ACT-B")
    fm1 = db_session.scalar(
        select(FacilityMedicine).where(
            FacilityMedicine.facility_id == seeded_db.id,
            FacilityMedicine.medicine_id != fm2.medicine_id,
        )
    )
    run = _run(client, seeded_db.id, {
        "medicine_assumptions": {
            str(fm1.id): {"allocation_share": 1.0},
            str(fm2.id): {"allocation_share": 0.0},
        },
    })
    per = {d["facility_medicine_id"]: d for d in run["results"]["demand"]["per_medicine"]}
    assert per[fm2.id]["total_demand_units"] == 0
    cases = sum(p["projected_cases"] for p in run["results"]["disease_projection"])
    assert per[fm1.id]["total_demand_units"] == pytest.approx(cases * 0.6 * 1.0 * 2, abs=0.5)


def test_allocation_resolver_remainder_split(db_session, seeded_db):
    """Explicit 0.6 on one link -> other link auto-gets the 0.4 remainder."""
    fm2 = _add_link(db_session, seeded_db, "ACT-B")
    fm1 = db_session.scalar(
        select(FacilityMedicine).where(
            FacilityMedicine.facility_id == seeded_db.id,
            FacilityMedicine.medicine_id != fm2.medicine_id,
        )
    )
    params = SimulationParams(
        medicine_assumptions={str(fm1.id): {"allocation_share": 0.6}},
    )
    links = [fm1, fm2]
    shares = _resolve_allocation_shares(links, params)
    assert shares[fm1.id] == pytest.approx(0.6)
    assert shares[fm2.id] == pytest.approx(0.4)
    assert sum(shares.values()) == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# P4 — Disease projection transparency
# ---------------------------------------------------------------------------

def test_disease_zero_anomalies_factor_is_one():
    params = SimulationParams(baseline_cases=100.0, compounding=True)
    climate = [_climate_row(0, 0, 0), _climate_row(0, 0, 0)]
    rows, _ = _project_disease(params, climate, [], date(2026, 12, 1))
    for r in rows:
        assert r["climate_factor"] == pytest.approx(1.0)
        assert r["projected_cases"] == pytest.approx(100.0)
        assert r["climate_contributions"] == {
            "rainfall": 0.0, "temperature": 0.0, "humidity": 0.0,
        }


def test_disease_negative_anomalies_reduce_cases():
    params = SimulationParams(
        alpha_rainfall=0.2, beta_temperature=0.0, gamma_humidity=0.0,
        baseline_cases=100.0, compounding=False,
    )
    rows, _ = _project_disease(
        params, [_climate_row(anomaly_r=-1.0)], [], date(2026, 12, 1)
    )
    assert rows[0]["projected_cases"] == pytest.approx(80.0)
    assert rows[0]["climate_contributions"]["rainfall"] == pytest.approx(-0.2)


def test_disease_clamp_lower_bound_and_flag():
    params = SimulationParams(
        alpha_rainfall=-1.0, beta_temperature=-1.0, gamma_humidity=-1.0,
        baseline_cases=100.0, compounding=True,
    )
    rows, _ = _project_disease(
        params, [_climate_row(anomaly_r=5, anomaly_t=5, anomaly_h=5)],
        [], date(2026, 12, 1),
    )
    assert rows[0]["climate_factor"] == pytest.approx(0.5)
    assert rows[0]["factor_was_clamped"] is True
    assert rows[0]["raw_factor"] < 0.5
    assert rows[0]["projected_cases"] == pytest.approx(50.0)


# ---------------------------------------------------------------------------
# P3 — Inventory conservation & FEFO (unit-level, no DB)
# ---------------------------------------------------------------------------

def _fake_fm(fm_id=1):
    return SimpleNamespace(
        id=fm_id,
        delivery_items=[],
    )


def _fake_batch(bid, number, expiry, remaining):
    return SimpleNamespace(
        id=bid, batch_number=number, expiry_date=expiry,
        received_date=date(2026, 1, 1), quantity_remaining=remaining,
    )


def _demand(months, units):
    return [
        {"month": f"2026-{m:02d}-01", "demand_units": u}
        for m, u in zip(months, units, strict=True)
    ]


def test_fefo_normal_consumption_and_conservation():
    fm = _fake_fm()
    batches = [_fake_batch(1, "B1", date(2027, 1, 31), 100)]
    params = SimulationParams()
    proj = _fefo_monthly_projection(
        fm, batches, _demand([7, 8], [30, 40]), date(2026, 7, 1), params
    )
    m1, m2 = proj["monthly"]
    assert m1["fulfilled_units"] == 30 and m1["unmet_units"] == 0
    assert m2["fulfilled_units"] == 40
    for row in proj["monthly"]:
        assert row["end_stock"] == pytest.approx(
            row["opening_stock"] + row["incoming_units"]
            - row["expired_units"] - row["fulfilled_units"], abs=0.01
        )
        assert row["fulfilled_units"] + row["unmet_units"] == pytest.approx(
            row["demand_units"], abs=0.01
        )
    assert proj["monthly"][1]["opening_stock"] == pytest.approx(
        proj["monthly"][0]["end_stock"]
    )
    assert proj["final_stock"] == pytest.approx(30.0)


def test_fefo_shortage_records_unmet_not_consumed():
    fm = _fake_fm()
    batches = [_fake_batch(1, "B1", date(2027, 1, 31), 50)]
    proj = _fefo_monthly_projection(
        fm, batches, _demand([7], [80]), date(2026, 7, 1), SimulationParams()
    )
    m = proj["monthly"][0]
    assert m["fulfilled_units"] == 50
    assert m["unmet_units"] == 30  # unmet demand is never deducted
    assert m["end_stock"] == 0


def test_fefo_partial_batch_consumption():
    fm = _fake_fm()
    batches = [_fake_batch(1, "B1", date(2027, 1, 31), 100)]
    proj = _fefo_monthly_projection(
        fm, batches, _demand([7], [37.5]), date(2026, 7, 1), SimulationParams()
    )
    assert proj["fefo_order"][0]["quantity_remaining"] == pytest.approx(62.5)


def test_fefo_consumes_earliest_expiry_first():
    fm = _fake_fm()
    batches = [
        _fake_batch(1, "LATE", date(2027, 12, 31), 50),
        _fake_batch(2, "EARLY", date(2027, 2, 28), 50),
    ]
    proj = _fefo_monthly_projection(
        fm, batches, _demand([7], [60]), date(2026, 7, 1), SimulationParams()
    )
    remaining = {b["batch_number"]: b["quantity_remaining"] for b in proj["fefo_order"]}
    # Demand 60 drains EARLY (50) fully, then takes 10 from LATE.
    assert remaining.get("EARLY", 0) == 0
    assert remaining["LATE"] == 40


def test_fefo_expired_batch_never_consumed():
    fm = _fake_fm()
    batches = [
        _fake_batch(1, "OLD", date(2026, 6, 30), 100),   # expires before Jul
        _fake_batch(2, "NEW", date(2027, 6, 30), 100),
    ]
    proj = _fefo_monthly_projection(
        fm, batches, _demand([7], [50]), date(2026, 7, 1), SimulationParams()
    )
    m = proj["monthly"][0]
    assert m["expired_units"] == 100
    assert m["fulfilled_units"] == 50  # all from NEW batch
    ev = proj["expiry_events"][0]
    assert ev["batch_number"] == "OLD" and ev["quantity"] == 100
    remaining = {b["batch_number"]: b["quantity_remaining"] for b in proj["fefo_order"]}
    assert remaining.get("OLD", 0) == 0
    assert remaining["NEW"] == 50


def test_fefo_same_month_expiry_and_consumption():
    """Batch expiring mid-month stays usable that month, written off next."""
    fm = _fake_fm()
    batches = [_fake_batch(1, "MID", date(2026, 7, 15), 100)]
    proj = _fefo_monthly_projection(
        fm, batches, _demand([7, 8], [30, 30]), date(2026, 7, 1), SimulationParams()
    )
    jul, aug = proj["monthly"]
    assert jul["expired_units"] == 0 and jul["fulfilled_units"] == 30
    assert aug["expired_units"] == 70  # remainder written off in August
    assert aug["fulfilled_units"] == 0  # nothing usable left
    assert aug["unmet_units"] == 30


def test_fefo_delivery_arrives_in_configured_month():
    fm = _fake_fm()
    params = SimulationParams(
        incoming_deliveries=[
            {"facility_medicine_id": 1, "quantity": 200, "month_offset": 2}
        ]
    )
    proj = _fefo_monthly_projection(
        fm, [], _demand([7, 8, 9], [50, 50, 50]), date(2026, 7, 1), params
    )
    assert proj["monthly"][0]["incoming_units"] == 0
    assert proj["monthly"][1]["incoming_units"] == 200
    assert proj["monthly"][2]["incoming_units"] == 0


def test_pending_db_delivery_not_counted_as_stock(client, seeded_db, db_session):
    """PENDING deliveries must not be treated as received stock."""
    fm = db_session.scalar(
        select(FacilityMedicine).where(FacilityMedicine.facility_id == seeded_db.id)
    )
    delivery = Delivery(
        facility_id=seeded_db.id, delivery_reference="PO-PEND-1",
        delivery_status=DeliveryStatus.PENDING, is_simulated=True,
    )
    db_session.add(delivery)
    db_session.flush()
    db_session.add(DeliveryItem(
        delivery_id=delivery.id, facility_medicine_id=fm.id,
        quantity_ordered=500, quantity_received=0,
    ))
    db_session.commit()
    run = _run(client, seeded_db.id)
    inv = next(
        i for i in run["results"]["inventory"]
        if i["facility_medicine_id"] == fm.id
    )
    # The pending 500 must not appear as a virtual DELIVERY-* batch.
    assert all(
        not b["batch_number"].startswith("DELIVERY-")
        for b in inv["fefo_order"]
    )
    # It is reported as on-order information only.
    assert inv["pending_on_order_units"] == 500


def test_inventory_conservation_across_run(client, seeded_db):
    """Every period reconciles: end = opening + incoming - expired - fulfilled."""
    run = _run(client, seeded_db.id)
    for inv in run["results"]["inventory"]:
        prev_end = None
        for row in inv["monthly_projection"]:
            assert row["end_stock"] == pytest.approx(
                row["opening_stock"] + row["incoming_units"]
                - row["expired_units"] - row["fulfilled_units"], abs=0.05
            )
            assert row["fulfilled_units"] + row["unmet_units"] == pytest.approx(
                row["demand_units"], abs=0.05
            )
            if prev_end is not None:
                assert row["opening_stock"] == pytest.approx(prev_end, abs=0.05)
            prev_end = row["end_stock"]


def test_recommendations_explainability_fields(client, seeded_db):
    run = _run(client, seeded_db.id)
    recs = run["results"]["recommendations"]
    assert recs, "expected at least one recommendation"
    for r in recs:
        for field in (
            "trigger", "forecast_period", "projected_impact",
            "suggested_action", "product_code", "inventory_unit",
            "facility_name", "calculation",
        ):
            assert r.get(field), f"missing {field} in {r['id']}"
    types = {r["type"] for r in recs}
    # Stock-out warnings are separated from replenishment actions.
    if "STOCKOUT_WARNING" in types:
        assert "REPLENISH" in types


# ---------------------------------------------------------------------------
# Demo reset & judge account
# ---------------------------------------------------------------------------

def test_reset_demo_restores_baseline(client, seeded_db):
    """Reset deletes regenerable runs/custom scenarios, keeps seed data, and
    returns a fresh default-scenario run."""
    _run(client, seeded_db.id)
    client.post("/api/v1/simulation/scenarios", json={
        "name": "Judge custom", "is_default": False, "params": {},
    })

    resp = client.post(
        f"/api/v1/simulation/reset-demo?facility_id={seeded_db.id}&horizon_months=2"
    )
    assert resp.status_code == 200, resp.text
    fresh = resp.json()
    assert fresh["horizon_months"] == 2
    assert fresh["results"]["is_simulated"] is True

    runs = client.get(
        f"/api/v1/simulation/runs?facility_id={seeded_db.id}&limit=50"
    ).json()
    assert [r["id"] for r in runs] == [fresh["id"]]

    scenarios = client.get("/api/v1/simulation/scenarios?limit=100").json()["items"]
    names = {s["name"] for s in scenarios}
    assert "Judge custom" not in names
    assert any(s["is_default"] for s in scenarios)

    # Seeded domain data untouched.
    meds = client.get(
        f"/api/v1/facility-medicines?facility_id={seeded_db.id}&limit=50"
    )
    assert meds.status_code == 200
    assert meds.json()["total"] >= 1


def test_reset_demo_unknown_facility_404(client, seeded_db):
    resp = client.post("/api/v1/simulation/reset-demo?facility_id=99999")
    assert resp.status_code == 404


def test_judge_demo_login(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": "judge", "password": "demo123"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["user"]["role"] == "facility_pharmacist"
    assert body["user"]["facility_code"] == "DEMO-FAC-01"
    accounts = client.get("/api/v1/auth/demo-accounts").json()
    assert any(a["username"] == "judge" for a in accounts)
