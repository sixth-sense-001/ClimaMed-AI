"""Tests for the Insight Assistant endpoint (grounded, read-only)."""

from datetime import date

import pytest
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.facility import Facility
from app.models.inventory import InventoryBatch
from app.models.medicine import FacilityMedicine, Medicine
from app.services.insight import build_context, rules_answer


@pytest.fixture()
def seeded_db(db_session: Session):
    """Minimal domain data: one facility, one medicine, one small batch."""
    Base.metadata.create_all(db_session.get_bind())
    facility = Facility(
        name="Insight Test Facility", facility_code="INS-01", district="D",
        province_or_region="P", country="RW", facility_type="clinic",
    )
    db_session.add(facility)
    db_session.flush()
    med = Medicine(
        product_code="ACT-I", generic_name="Insight ACT",
        medicine_category="ACT", inventory_unit="course",
    )
    db_session.add(med)
    db_session.flush()
    fm = FacilityMedicine(facility_id=facility.id, medicine_id=med.id)
    db_session.add(fm)
    db_session.flush()
    db_session.add(InventoryBatch(
        facility_medicine_id=fm.id, batch_number="IB1",
        quantity_received=20, quantity_remaining=20,
        received_date=date(2026, 1, 1),
        expiry_date=date(2027, 6, 1),
        is_simulated=True,
    ))
    db_session.commit()
    return facility


def _run(client, facility_id, override=None):
    payload = {"facility_id": facility_id, "horizon_months": 3}
    if override:
        payload["params_override"] = override
    resp = client.post("/api/v1/simulation/runs", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _fmt(v) -> str:
    """Mirror of the explainer's number formatting."""
    s = f"{float(v):,.1f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def _ask(client, run_id, question, compare_run_id=None):
    payload = {"run_id": run_id, "question": question}
    if compare_run_id is not None:
        payload["compare_run_id"] = compare_run_id
    return client.post("/api/v1/insights/ask", json=payload)


def test_ask_returns_grounded_answer_for_selected_run(client, seeded_db):
    run = _run(client, seeded_db.id)
    resp = _ask(client, run["id"], "Explain this forecast")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["run_id"] == run["id"]
    assert body["mode"] in ("llm", "rules")
    # Answer must reference actual stored values, not fabricated ones.
    first = run["results"]["disease_projection"][0]["projected_cases"]
    assert _fmt(first) in body["answer"]


def test_context_matches_selected_run_not_latest(client, seeded_db):
    """Asking about an older run must use that run's data, not the newest."""
    run_a = _run(client, seeded_db.id)
    run_b = _run(client, seeded_db.id, {"baseline_cases": 777.0})
    assert run_a["id"] != run_b["id"]
    kpi_a = run_a["results"]["kpis"]["total_projected_cases"]
    kpi_b = run_b["results"]["kpis"]["total_projected_cases"]
    assert kpi_a != kpi_b
    resp = _ask(client, run_a["id"], "What assumptions should I be aware of?")
    assert resp.status_code == 200
    body = resp.json()
    assert body["run_id"] == run_a["id"]
    assert _fmt(kpi_a) in body["answer"]
    assert _fmt(kpi_b) not in body["answer"]


def test_forecast_answer_uses_actual_projection_values(client, seeded_db):
    run = _run(client, seeded_db.id)
    proj = run["results"]["disease_projection"]
    resp = _ask(client, run["id"], "Why are projected disease cases "
                "increasing or decreasing?")
    body = resp.json()
    # Both endpoint values from the stored projection must appear.
    assert _fmt(proj[0]["projected_cases"]) in body["answer"]
    assert _fmt(proj[-1]["projected_cases"]) in body["answer"]


def test_inventory_risk_answer_uses_actual_stock_and_demand(client, seeded_db,
                                                          db_session):
    """Force a stock-out via a negative inventory adjustment, then ask."""
    fm = db_session.query(FacilityMedicine).filter_by(
        facility_id=seeded_db.id).one()
    run = _run(client, seeded_db.id, {
        "inventory_adjustments": [
            {"facility_medicine_id": fm.id, "delta_units": -20}
        ],
        "baseline_cases": 500.0,
    })
    assert run["results"]["inventory"][0]["stockout_months"]
    resp = _ask(client, run["id"],
                "Which medicine faces the highest shortage risk?")
    body = resp.json()
    assert "ACT-I" in body["answer"]
    inv = run["results"]["inventory"][0]
    assert _fmt(inv["current_stock"]) in body["answer"]


def test_recommendation_answer_matches_stored_trigger_and_quantity(
        client, seeded_db, db_session):
    fm = db_session.query(FacilityMedicine).filter_by(
        facility_id=seeded_db.id).one()
    run = _run(client, seeded_db.id, {
        "inventory_adjustments": [
            {"facility_medicine_id": fm.id, "delta_units": -20}
        ],
        "baseline_cases": 500.0,
    })
    recs = run["results"]["recommendations"]
    assert recs, "expected at least one recommendation"
    resp = _ask(client, run["id"],
                "Explain the replenishment recommendation")
    body = resp.json()
    for rec in recs:
        if rec["type"] in ("REPLENISH", "LOW_SAFETY_STOCK"):
            assert rec["trigger"] in body["answer"]
            assert str(rec["suggested_quantity"]) in body["answer"]
            break


def test_unknown_question_gets_transparent_fallback(client, seeded_db):
    run = _run(client, seeded_db.id)
    resp = _ask(client, run["id"], "xyzzy plugh frobnicate")
    assert resp.status_code == 200
    body = resp.json()
    # Fallback explains capabilities and summarises stored KPIs — no
    # fabricated forecast numbers beyond what the run contains.
    assert "Try asking" in body["answer"]
    assert _fmt(run["results"]["kpis"]["total_projected_cases"]) in \
        body["answer"]


def test_missing_context_does_not_fabricate(client, seeded_db):
    """A run with empty results must not produce invented values."""
    run = _run(client, seeded_db.id)
    # Directly exercise the rules engine against an empty-results context.
    class FakeRun:
        id = run["id"]
        scenario_id = run["scenario_id"]
        facility_id = run["facility_id"]
        horizon_months = run["horizon_months"]
        created_at = None
        results = {}
    ctx = build_context(FakeRun())
    answer = rules_answer("Explain this forecast", ctx)
    assert "no disease projection data" in answer


def test_compare_requires_second_run_or_explains_limitation(
        client, seeded_db):
    run = _run(client, seeded_db.id)
    resp = _ask(client, run["id"], "Compare this run with the baseline")
    assert resp.status_code == 200
    body = resp.json()
    # Without a compare run the answer must say so transparently.
    assert "compare_run_id" in body
    if body["compare_run_id"] is None:
        assert "only" in body["answer"].lower() or "baseline" in body["answer"].lower()


def test_compare_two_runs_reports_kpi_deltas(client, seeded_db):
    run_a = _run(client, seeded_db.id)
    run_b = _run(client, seeded_db.id, {"rainfall_multiplier": 2.0})
    resp = _ask(client, run_b["id"], "Compare this run with the baseline",
                compare_run_id=run_a["id"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["compare_run_id"] == run_a["id"]
    assert f"#{run_b['id']}" in body["answer"]
    assert f"#{run_a['id']}" in body["answer"]


def test_unknown_run_returns_404(client, db_session):
    Base.metadata.create_all(db_session.get_bind())
    resp = _ask(client, 999999, "Explain this forecast")
    assert resp.status_code == 404


def test_compare_same_run_rejected(client, seeded_db):
    run = _run(client, seeded_db.id)
    resp = _ask(client, run["id"], "Compare", compare_run_id=run["id"])
    assert resp.status_code == 422


def test_llm_failure_falls_back_to_rules(client, seeded_db, monkeypatch):
    """An unreachable LLM endpoint must not break the endpoint."""
    from app.core.config import get_settings
    settings = get_settings()
    monkeypatch.setattr(settings, "insight_llm_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "insight_llm_base_url",
                        "http://127.0.0.1:9")  # discard port — fast fail
    monkeypatch.setattr(settings, "insight_llm_timeout_seconds", 2.0)
    run = _run(client, seeded_db.id)
    resp = _ask(client, run["id"], "Explain this forecast")
    assert resp.status_code == 200
    body = resp.json()
    assert body["mode"] == "rules"
    assert "test-key-not-real" not in body["answer"]


def test_response_never_contains_api_key(client, seeded_db, monkeypatch):
    from app.core.config import get_settings
    settings = get_settings()
    monkeypatch.setattr(settings, "insight_llm_api_key", "sk-secret-xyz")
    run = _run(client, seeded_db.id)
    resp = _ask(client, run["id"], "Explain this forecast")
    assert resp.status_code == 200
    assert "sk-secret-xyz" not in resp.text


def test_synthetic_data_and_limitations_disclosed(client, seeded_db):
    run = _run(client, seeded_db.id)
    resp = _ask(client, run["id"], "What assumptions should I be aware of?")
    body = resp.json()
    low = body["answer"].lower()
    assert "simulated" in low or "synthetic" in low or "illustrative" in low
    assert "not" in low  # contains negations like 'not validated'


def test_assistant_is_read_only(client, seeded_db):
    """Asking questions must not create runs or mutate recommendations."""
    run = _run(client, seeded_db.id)
    before = client.get("/api/v1/simulation/runs").json()
    for q in ["Explain this forecast", "Recommend an order",
              "Approve the replenishment"]:
        resp = _ask(client, run["id"], q)
        assert resp.status_code == 200
    after = client.get("/api/v1/simulation/runs").json()
    assert len(before) == len(after)
    statuses = {r["id"]: r["status"]
                for r in run["results"]["recommendations"]}
    fresh = client.get(f"/api/v1/simulation/runs/{run['id']}").json()
    for rec in fresh["results"]["recommendations"]:
        assert rec["status"] == statuses[rec["id"]]
