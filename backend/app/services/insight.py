"""ClimaMed AI Insight Assistant — grounded explanations of simulation runs.

The assistant answers questions about a *persisted* SimulationRun using only
the values stored in that run's ``results`` JSON. It never re-runs the
simulation, never mutates inventory, and never fabricates numbers.

Two answer paths exist:

- ``llm``: an optional OpenAI-compatible chat-completions call, enabled only
  when ``INSIGHT_LLM_API_KEY`` is configured. The API key stays on the
  backend; it is never sent to the frontend.
- ``rules``: a deterministic, formula-based explainer that classifies the
  question and renders answers strictly from stored run values. This is the
  default and is also the fallback whenever the LLM path is unavailable or
  fails — the UI always discloses which mode produced the answer.
"""

import json
import re

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.simulation import SimulationRun
from app.services import simulation as simulation_service

SYSTEM_PROMPT = (
    "You are ClimaMed AI Insight Assistant. Explain the provided ClimaMed AI "
    "simulation data clearly and cautiously. Use only values, assumptions, and "
    "results present in the supplied context. Do not invent numerical "
    "predictions, datasets, clinical facts, or recommendations. Distinguish "
    "synthetic simulation results from real-world evidence. If the context "
    "does not contain the answer, say so. You are a decision-support "
    "explainer, not a clinical authority. Never diagnose, prescribe, or claim "
    "the simulation is clinically validated."
)

RULES_FALLBACK_NOTE = (
    "(Rule-based explainer — no LLM configured or the AI service was "
    "unavailable. Configure INSIGHT_LLM_API_KEY on the backend to enable "
    "free-form answers.)"
)

# ---------------------------------------------------------------------------
# Context builder — trims a persisted run down to what is needed to answer
# questions. Everything comes verbatim from run.results; nothing is derived
# except lightweight comparison deltas.
# ---------------------------------------------------------------------------

def _trim_disease_projection(rows: list[dict]) -> list[dict]:
    return [
        {
            "month": p.get("month"),
            "projected_cases": p.get("projected_cases"),
            "lower_bound": p.get("lower_bound"),
            "upper_bound": p.get("upper_bound"),
            "climate_factor": p.get("climate_factor"),
            "raw_factor": p.get("raw_factor"),
            "factor_was_clamped": p.get("factor_was_clamped"),
            "climate_contributions": p.get("climate_contributions"),
        }
        for p in rows
    ]


def _trim_demand(results: dict) -> dict:
    demand = results.get("demand") or {}
    per = []
    for d in demand.get("per_medicine", []):
        per.append({
            "facility_medicine_id": d.get("facility_medicine_id"),
            "product_code": d.get("product_code"),
            "generic_name": d.get("generic_name"),
            "inventory_unit": d.get("inventory_unit"),
            "treatment_eligibility": d.get("treatment_eligibility"),
            "units_per_course": d.get("units_per_course"),
            "allocation_share": d.get("allocation_share"),
            "monthly_demand": d.get("monthly_demand"),
            "total_demand_units": d.get("total_demand_units"),
        })
    return {"per_medicine": per, "totals": demand.get("totals", [])}


def _trim_inventory(results: dict) -> list[dict]:
    out = []
    for inv in results.get("inventory", []):
        out.append({
            "facility_medicine_id": inv.get("facility_medicine_id"),
            "product_code": inv.get("product_code"),
            "generic_name": inv.get("generic_name"),
            "inventory_unit": inv.get("inventory_unit"),
            "current_stock": inv.get("current_stock"),
            "safety_stock_target": inv.get("safety_stock_target"),
            "avg_monthly_demand": inv.get("avg_monthly_demand"),
            "final_projected_stock": inv.get("final_projected_stock"),
            "stockout_months": inv.get("stockout_months", []),
            "monthly_projection": inv.get("monthly_projection", []),
            "expiry_events": inv.get("expiry_events", []),
            "expiry_alerts": inv.get("expiry_alerts", []),
            "pending_on_order_units": inv.get("pending_on_order_units"),
            "expiry_convention": inv.get("expiry_convention"),
            "fefo_order": inv.get("fefo_order", []),
        })
    return out


def build_context(run: SimulationRun,
                  compare_run: SimulationRun | None = None) -> dict:
    """Assemble the JSON context sent to the LLM / used by the rule engine."""
    r = run.results or {}
    ctx = {
        "run_id": run.id,
        "scenario_id": run.scenario_id,
        "facility_id": run.facility_id,
        "horizon_months": run.horizon_months,
        "run_created_at": run.created_at.isoformat()
        if run.created_at else None,
        "is_simulated": r.get("is_simulated"),
        "disclaimer": r.get("disclaimer"),
        "facility": r.get("facility"),
        "scenario": r.get("scenario"),
        "projection_start_month": r.get("projection_start_month"),
        "parameters": r.get("parameters"),
        "derived_baselines": r.get("derived_baselines"),
        "formulas": r.get("formulas"),
        "projection_notes": r.get("projection_notes"),
        "kpis": r.get("kpis"),
        "disease_projection": _trim_disease_projection(
            r.get("disease_projection", [])
        ),
        "disease_history_monthly": (r.get("disease_history_monthly") or [])[-12:],
        "climate_projection": r.get("climate_projection", []),
        "demand": _trim_demand(r),
        "inventory": _trim_inventory(r),
        "recommendations": r.get("recommendations", []),
    }
    if compare_run is not None:
        cr = compare_run.results or {}
        ctx["comparison_run"] = {
            "run_id": compare_run.id,
            "facility_id": compare_run.facility_id,
            "scenario": cr.get("scenario"),
            "horizon_months": compare_run.horizon_months,
            "parameters": cr.get("parameters"),
            "kpis": cr.get("kpis"),
            "total_projected_cases": sum(
                p.get("projected_cases", 0)
                for p in cr.get("disease_projection", [])
            ),
            "per_medicine_demand": [
                {
                    "product_code": d.get("product_code"),
                    "total_demand_units": d.get("total_demand_units"),
                    "inventory_unit": d.get("inventory_unit"),
                }
                for d in (cr.get("demand") or {}).get("per_medicine", [])
            ],
        }
    return ctx


# ---------------------------------------------------------------------------
# Deterministic rule-based explainer
# ---------------------------------------------------------------------------

def _f(value) -> str:
    """Format a numeric value for display (1 decimal, trailing .0 stripped)."""
    if value is None:
        return "n/a"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{v:,.1f}".rstrip("0").rstrip(".") if "." in f"{v:,.1f}" else f"{v:,.0f}"


def _month_label(iso: str | None) -> str:
    if not iso:
        return "unknown month"
    try:
        y, m, _ = iso.split("-")
        return f"{int(m):02d}/{y}"
    except (ValueError, AttributeError):
        return str(iso)


def _classify(question: str) -> str:
    q = question.lower()
    if re.search(r"\b(compare|comparison|baseline|versus|\bvs\b|differ|another run|other run|scenario.*(differ|compar))", q):
        return "compare"
    if re.search(r"\bexpir|write.?off|wast|batch", q):
        return "expiry"
    if re.search(r"replenish|reorder|re-order|recommend|suggest|order\b|purchase|top.?up", q):
        return "replenish"
    if re.search(r"stock.?out|stockout|shortage|unmet|run out|stock risk|out of stock", q):
        return "stockout"
    if re.search(r"\bdemand\b|allocat|per.?medicine|units per course|eligib", q):
        return "demand"
    if re.search(r"climate|rain|temperat|humid|weather|anomal|season", q):
        return "climate"
    if re.search(r"assumption|limitation|caveat|synthetic|confidence|validat|real[- ]world|calibrat|uncertain", q):
        return "assumptions"
    if re.search(r"why|forecast|project|increas|decreas|declin|trend|predict|case", q):
        return "forecast"
    if re.search(r"\bkpi\b|\bgraph\b|\bchart\b|what does|metric|mean\b|explain", q):
        return "kpi"
    return "fallback"


def _ans_forecast(ctx: dict) -> str:
    proj = ctx.get("disease_projection") or []
    if not proj:
        return ("This run has no disease projection data stored, so I cannot "
                "explain a forecast trend for it.")
    first, last = proj[0], proj[-1]
    base = (ctx.get("derived_baselines") or {}).get("baseline_cases")
    direction = (
        "increase" if last["projected_cases"] > first["projected_cases"]
        else "decrease" if last["projected_cases"] < first["projected_cases"]
        else "stay flat"
    )
    verb = "to increase" if direction == "increase" else \
        "to decrease" if direction == "decrease" else "to stay flat"
    lines = [
        f"Projected cases move from {_f(first['projected_cases'])} in "
        f"{_month_label(first.get('month'))} to {_f(last['projected_cases'])} "
        f"in {_month_label(last.get('month'))} — cases are projected {verb} "
        f"over the "
        f"{ctx.get('horizon_months')}-month horizon (all simulated values).",
    ]
    if base is not None:
        lines.append(
            f"The projection starts from a baseline of {_f(base)} cases "
            f"(derived from the facility's stored monthly disease history or "
            f"an explicit baseline_cases parameter)."
        )
    # Dominant climate driver across the horizon.
    contrib_totals = {"rainfall": 0.0, "temperature": 0.0, "humidity": 0.0}
    clamped = 0
    for p in proj:
        c = p.get("climate_contributions") or {}
        for k in contrib_totals:
            contrib_totals[k] += c.get(k, 0.0) or 0.0
        if p.get("factor_was_clamped"):
            clamped += 1
    dominant = max(contrib_totals, key=lambda k: abs(contrib_totals[k]))
    lines.append(
        f"Climate contribution over the horizon: rainfall "
        f"{contrib_totals['rainfall']:+.3f}, temperature "
        f"{contrib_totals['temperature']:+.3f}, humidity "
        f"{contrib_totals['humidity']:+.3f} (summed monthly terms of "
        f"P_next = P_prev * (1 + αR + βT + γH)). The largest absolute driver "
        f"is {dominant}."
    )
    if clamped:
        lines.append(
            f"Note: the monthly climate factor hit its [0.5, 1.8] clamp in "
            f"{clamped} month(s); 'raw_factor' in the data shows the "
            f"unclamped value."
        )
    params = ctx.get("parameters") or {}
    lines.append(
        f"Parameters used: compounding={'on' if params.get('compounding') else 'off'}; "
        f"α={_f(params.get('alpha_rainfall'))}, β={_f(params.get('beta_temperature'))}, "
        f"γ={_f(params.get('gamma_humidity'))}; rainfall multiplier "
        f"{_f(params.get('rainfall_multiplier'))}×, temperature anomaly "
        f"{_f(params.get('temperature_anomaly_c'))}°C, humidity delta "
        f"{_f(params.get('humidity_delta_pct'))}%."
    )
    lines.append(
        "These are illustrative simulated projections — not a validated "
        "epidemiological forecast."
    )
    return "\n\n".join(lines)


def _ans_climate(ctx: dict) -> str:
    clim = ctx.get("climate_projection") or []
    if not clim:
        return "No climate projection data is stored for this run."
    first, last = clim[0], clim[-1]
    lines = [
        f"The run projects {len(clim)} months of climate inputs starting "
        f"{_month_label(ctx.get('projection_start_month'))} (month offsets "
        f"from {_month_label(first.get('month'))}).",
        f"First projected month: rainfall {_f(first.get('rainfall_mm'))} mm, "
        f"temperature {_f(first.get('temperature_c'))} °C, humidity "
        f"{_f(first.get('humidity_pct'))} %. Last month: rainfall "
        f"{_f(last.get('rainfall_mm'))} mm, temperature "
        f"{_f(last.get('temperature_c'))} °C, humidity {_f(last.get('humidity_pct'))} %.",
    ]
    base = (ctx.get("derived_baselines") or {}).get("climate_baseline") or {}
    if base:
        parts = []
        for k, label in (("rainfall_mm", "rainfall"),
                         ("mean_temperature_c", "temperature"),
                         ("relative_humidity_pct", "humidity")):
            b = base.get(k)
            if b:
                parts.append(
                    f"{label} baseline mean {_f(b.get('mean'))} (std {_f(b.get('std'))})"
                )
        if parts:
            lines.append("Trailing-12-month baselines used: " + "; ".join(parts) + ".")
    params = ctx.get("parameters") or {}
    lines.append(
        f"Scenario drivers: rainfall_multiplier="
        f"{_f(params.get('rainfall_multiplier'))}×, temperature_anomaly_c="
        f"{_f(params.get('temperature_anomaly_c'))}, humidity_delta_pct="
        f"{_f(params.get('humidity_delta_pct'))}."
    )
    lines.append(
        "Climate anomalies are z-scores versus the facility's trailing "
        "12-month climate history and feed the illustrative disease formula "
        "via α/β/γ coefficients."
    )
    return "\n\n".join(lines)


def _ans_demand(ctx: dict) -> str:
    demand = ctx.get("demand") or {}
    per = demand.get("per_medicine") or []
    if not per:
        return "This run has no per-medicine demand data stored."
    lines = [
        "Medicine demand is computed as D = P × E × A × U — projected "
        "cases × treatment eligibility × allocation share × units per "
        "course. Allocation shares partition the eligible patient pool so "
        "alternative products never double-count cases."
    ]
    for d in per:
        lines.append(
            f"• {d.get('product_code')} ({d.get('generic_name')}): "
            f"{_f(d.get('total_demand_units'))} {d.get('inventory_unit')} over "
            f"the horizon; eligibility {_f((d.get('treatment_eligibility') or 0) * 100)}%, "
            f"allocation share {_f((d.get('allocation_share') or 0) * 100)}%, "
            f"{_f(d.get('units_per_course'))} units/course."
        )
    totals = demand.get("totals") or []
    if totals:
        lines.append(
            f"Total across products: {_f(sum(t.get('total_units', 0) for t in totals))} "
            f"units (mixed inventory units — see each product's unit)."
        )
    return "\n\n".join(lines)


def _ans_stockout(ctx: dict) -> str:
    inv = ctx.get("inventory") or []
    risk = [i for i in inv if i.get("stockout_months")]
    if not risk:
        return (
            "No medicine in this run has projected stock-out months. "
            "Closing stocks stay above zero demand fulfilment throughout "
            "the horizon (simulated FEFO projection)."
        )
    lines = [
        f"{len(risk)} product(s) show projected stock-outs in this run:"
    ]
    for i in risk:
        months = [m for m in (i.get("monthly_projection") or [])
                  if (m.get("unmet_units") or 0) > 0]
        unmet_total = sum(m.get("unmet_units", 0) for m in months)
        lines.append(
            f"• {i.get('product_code')} ({i.get('generic_name')}): unmet "
            f"demand in {len(i.get('stockout_months') or [])} month(s) "
            f"({_month_label(i['stockout_months'][0])} → "
            f"{_month_label(i['stockout_months'][-1])}), total unmet "
            f"{_f(unmet_total)} {i.get('inventory_unit')}; current stock "
            f"{_f(i.get('current_stock'))}, projected final stock "
            f"{_f(i.get('final_projected_stock'))}, safety target "
            f"{_f(i.get('safety_stock_target'))} {i.get('inventory_unit')}."
        )
    lines.append(
        "FEFO consumption (earliest expiry first) plus monthly disease-driven "
        "demand produce the unmet units; pending deliveries are not counted "
        "as stock."
    )
    return "\n\n".join(lines)


def _ans_replenish(ctx: dict) -> str:
    recs = ctx.get("recommendations") or []
    if not recs:
        return (
            "This run generated no recommendations — no stock-outs, safety-"
            "stock breaches, expiry risks, or excess-stock advisories were "
            "detected in the simulated projection."
        )
    lines = [
        f"The run contains {len(recs)} recommendation(s). These are "
        "explainable advisories for human review — the system never orders, "
        "approves, or dispenses anything automatically."
    ]
    for r in recs:
        qty = r.get("suggested_quantity") or 0
        lines.append(
            f"• [{r.get('severity', 'n/a')}] {r.get('title')} — "
            f"{r.get('product_code') or ''} · trigger: {r.get('trigger')}; "
            f"suggested quantity: {_f(qty)} {r.get('inventory_unit') or ''}; "
            f"status: {r.get('status')}. Calculation: {r.get('calculation')}"
        )
    return "\n\n".join(lines)


def _ans_expiry(ctx: dict) -> str:
    inv = ctx.get("inventory") or []
    alerts = [(i, a) for i in inv for a in (i.get("expiry_alerts") or [])]
    events = [(i, e) for i in inv for e in (i.get("expiry_events") or [])]
    if not alerts and not events:
        return (
            "No batch expiry risk or expiry write-off events were recorded in "
            "this run's simulated projection."
        )
    lines = []
    if alerts:
        lines.append("Batches at expiry risk (within the warning window):")
        for i, a in alerts:
            lines.append(
                f"• {i.get('product_code')}: batch {a.get('batch_number')} "
                f"expires {a.get('expiry_date')} with "
                f"{_f(a.get('quantity_at_risk'))} {i.get('inventory_unit')} on hand."
            )
    if events:
        lines.append("Projected expiry write-offs during the horizon:")
        for i, e in events[:10]:
            lines.append(
                f"• {i.get('product_code')}: batch {e.get('batch_number')} "
                f"(expiry {e.get('expiry_date')}) writes off "
                f"{_f(e.get('quantity'))} {i.get('inventory_unit')} in "
                f"{_month_label(e.get('month'))}."
            )
        if len(events) > 10:
            lines.append(f"…and {len(events) - 10} more expiry event(s).")
    lines.append(
        "FEFO ordering consumes earliest-expiry stock first; a batch stays "
        "usable through the end of its expiry month and is written off at the "
        "start of the following month."
    )
    return "\n\n".join(lines)


def _ans_compare(ctx: dict, has_compare: bool) -> str:
    if not has_compare:
        return (
            "I can only compare runs when a second run is supplied. This "
            "answer covers run #"
            f"{ctx.get('run_id')} alone. To compare, select a baseline run "
            "(e.g. via the 'Compare this run with the baseline' suggestion "
            "or the Reports page scenario comparison)."
        )
    cur, other = ctx, ctx.get("comparison_run") or {}
    ck, ok = cur.get("kpis") or {}, other.get("kpis") or {}
    horizon_note = (
        f"This run covers a {ctx.get('horizon_months')}-month horizon; the "
        f"baseline covers {other.get('horizon_months')} month(s)."
        if ctx.get("horizon_months") != other.get("horizon_months")
        else f"Both runs cover a {ctx.get('horizon_months')}-month horizon."
    )
    lines = [
        f"Comparing run #{cur.get('run_id')} "
        f"(scenario \"{(cur.get('scenario') or {}).get('name', 'default')}\") "
        f"with run #{other.get('run_id')} "
        f"(scenario \"{(other.get('scenario') or {}).get('name', 'default')}\"). "
        "All values are simulated.",
        horizon_note + " Case/demand totals below are sums across all months "
        "of each run's horizon — they are not monthly values.",
        "| KPI | This run | Baseline | Δ (baseline − this run) |",
        "|---|---|---|---|",
    ]
    pairs = [
        ("Projected cases (horizon total)", "total_projected_cases"),
        ("Demand units (horizon total, mixed units)", "total_estimated_demand_units"),
        ("Current stock units", "current_total_stock_units"),
        ("Stock-out alerts", "stockout_alerts"),
        ("Expiry alerts", "expiry_alerts"),
        ("Open recommendations", "open_recommendations"),
    ]
    for label, key in pairs:
        a, b = ck.get(key), ok.get(key)
        if a is None or b is None:
            continue
        delta = b - a
        lines.append(
            f"| {label} | {_f(a)} | {_f(b)} | {delta:+,.1f} |"
        )
    cp = cur.get("parameters") or {}
    op = other.get("parameters") or {}
    def _pv(v):
        return "auto (from history)" if v is None else str(v)

    diffs = [
        f"{k}: {_pv(cur_val)} → {_pv(other_val)}"
        for k in ("rainfall_multiplier", "temperature_anomaly_c",
                  "humidity_delta_pct", "alpha_rainfall", "beta_temperature",
                  "gamma_humidity", "baseline_cases", "compounding")
        if (cur_val := cp.get(k)) != (other_val := op.get(k))
    ]
    if diffs:
        lines.append("Parameter differences (this run → baseline): "
                     + "; ".join(diffs) + ".")
    else:
        lines.append("The stored scenario parameters are identical between "
                     "the two runs.")
    same_facility = (
        cur.get("facility_id") is not None
        and cur.get("facility_id") == other.get("facility_id")
    )
    lines.append(
        "Differences reflect scenario inputs only — both runs share the "
        "same facility and observed (synthetic) history."
        if same_facility
        else "Note: these runs belong to DIFFERENT facilities — differences "
             "may reflect facility, inventory, or history differences as "
             "well as scenario parameters."
    )
    return "\n".join(lines)


def _ans_assumptions(ctx: dict) -> str:
    lines = [
        (ctx.get("disclaimer")
         or "DEMONSTRATION MODE — synthetic data and illustrative assumptions."),
        "Formulas used by this run:",
    ]
    formulas = ctx.get("formulas") or {}
    for k, v in formulas.items():
        lines.append(f"• {k}: {v}")
    notes = ctx.get("projection_notes") or []
    if notes:
        lines.append("Projection notes:")
        lines.extend(f"• {n}" for n in notes)
    kpis = ctx.get("kpis") or {}
    lines.append(
        f"Run KPIs: {_f(kpis.get('total_projected_cases'))} projected cases "
        f"(horizon total), "
        f"{_f(kpis.get('total_estimated_demand_units'))} estimated demand "
        f"units, {_f(kpis.get('current_total_stock_units'))} current stock "
        f"units, {kpis.get('stockout_alerts', 0)} stock-out alerts, "
        f"{kpis.get('expiry_alerts', 0)} expiry alerts, "
        f"{kpis.get('open_recommendations', 0)} open recommendations."
    )
    lines.append(
        "Limitations: coefficients and demand assumptions are configurable "
        "illustration parameters, not validated epidemiological or clinical "
        "estimates; uncertainty bands are illustrative scenario ranges, not "
        "calibrated confidence intervals; recommendations require human "
        "review and are not orders."
    )
    return "\n\n".join(lines)


def _ans_kpi(ctx: dict) -> str:
    kpis = ctx.get("kpis") or {}
    proj = ctx.get("disease_projection") or []
    lines = [
        "Headline KPIs for this run (all simulated). 'Projected cases' and "
        "'demand units' are totals summed across the whole forecast horizon, "
        "not single-month values:",
        f"• Projected cases (horizon total): {_f(kpis.get('total_projected_cases'))}",
        f"• Estimated medicine demand (horizon total): {_f(kpis.get('total_estimated_demand_units'))} units (mixed units across products)",
        f"• Current simulated stock on hand: {_f(kpis.get('current_total_stock_units'))} units",
        f"• Stock-out alerts: {kpis.get('stockout_alerts', 0)} · Expiry alerts: {kpis.get('expiry_alerts', 0)} · Open recommendations: {kpis.get('open_recommendations', 0)}",
    ]
    if proj:
        lines.append(
            f"• Forecast window: {_month_label(ctx.get('projection_start_month'))} → "
            f"{_month_label(proj[-1].get('month'))} ({ctx.get('horizon_months')} months), "
            f"baseline {_f((ctx.get('derived_baselines') or {}).get('baseline_cases'))} cases."
        )
    lines.append(
        "Graphs on the dashboard plot these stored series: disease history vs "
        "projection (with illustrative bounds), climate drivers, per-medicine "
        "demand, and FEFO stock position."
    )
    return "\n\n".join(lines)


def _ans_fallback(ctx: dict) -> str:
    kpis = ctx.get("kpis") or {}
    return (
        "I can explain this simulation run using its stored data. Try asking "
        "about:\n"
        "• the forecast ('Explain this forecast', 'Why are cases increasing?')\n"
        "• climate drivers ('Which climate inputs contributed?')\n"
        "• medicine demand ('Why did medicine demand change?')\n"
        "• inventory risk ('Which medicine faces the highest shortage risk?', "
        "'What could cause this expiry risk?')\n"
        "• recommendations ('Explain the replenishment recommendation')\n"
        "• comparisons ('Compare this run with the baseline')\n"
        "• assumptions ('What assumptions should I be aware of?')\n\n"
        f"Run #{ctx.get('run_id')} summary: scenario "
        f"\"{(ctx.get('scenario') or {}).get('name', 'default')}\", facility "
        f"\"{(ctx.get('facility') or {}).get('name', 'unknown')}\", "
        f"{ctx.get('horizon_months')}-month horizon, "
        f"{_f(kpis.get('total_projected_cases'))} projected cases, "
        f"{_f(kpis.get('total_estimated_demand_units'))} demand units, "
        f"{_f(kpis.get('current_total_stock_units'))} stock units — all "
        "simulated values."
    )


_RULE_ANSWERS = {
    "forecast": _ans_forecast,
    "climate": _ans_climate,
    "demand": _ans_demand,
    "stockout": _ans_stockout,
    "replenish": _ans_replenish,
    "expiry": _ans_expiry,
    "assumptions": _ans_assumptions,
    "kpi": _ans_kpi,
}


def rules_answer(question: str, context: dict) -> str:
    """Deterministic grounded answer built only from stored run values."""
    intent = _classify(question)
    if intent == "compare":
        text = _ans_compare(context, "comparison_run" in context)
    elif intent == "fallback":
        text = _ans_fallback(context)
    else:
        text = _RULE_ANSWERS[intent](context)
    return f"{text}\n\n{RULES_FALLBACK_NOTE}"


# ---------------------------------------------------------------------------
# LLM path (optional — only when INSIGHT_LLM_API_KEY is configured)
# ---------------------------------------------------------------------------

def _llm_answer(question: str, context: dict) -> str | None:
    settings = get_settings()
    if not settings.insight_llm_api_key:
        return None
    url = settings.insight_llm_base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": settings.insight_llm_model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Question: {question}\n\n"
                    "ClimaMed AI simulation context (JSON, simulated data "
                    "only):\n"
                    f"{json.dumps(context, indent=2, default=str)}"
                ),
            },
        ],
    }
    try:
        resp = httpx.post(
            url,
            json=payload,
            headers={
                "Authorization": f"Bearer {settings.insight_llm_api_key}",
                "Content-Type": "application/json",
            },
            timeout=settings.insight_llm_timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        if isinstance(content, str) and content.strip():
            return content.strip()
    except Exception:
        return None
    return None


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def answer_question(
    db: Session,
    run_id: int,
    question: str,
    compare_run_id: int | None = None,
) -> dict:
    """Answer a question about a persisted run. Read-only — never mutates."""
    run = simulation_service.get_run(db, run_id)
    compare_run = None
    if compare_run_id is not None:
        compare_run = simulation_service.get_run(db, compare_run_id)

    context = build_context(run, compare_run)
    question = question.strip()

    answer = _llm_answer(question, context)
    if answer is not None:
        return {
            "run_id": run.id,
            "compare_run_id": compare_run.id if compare_run else None,
            "mode": "llm",
            "answer": answer,
        }
    return {
        "run_id": run.id,
        "compare_run_id": compare_run.id if compare_run else None,
        "mode": "rules",
        "answer": rules_answer(question, context),
    }
