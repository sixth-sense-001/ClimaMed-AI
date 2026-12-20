import { useEffect, useMemo, useState } from "react";
import { DemoModeBanner } from "../components/DemoModeBanner";
import { PageHeader } from "../components/PageHeader";
import { StatusPill } from "../components/StatusPill";
import { useSimulation } from "../context/SimulationContext";
import { fetchRun, fetchRuns } from "../services/simulationService";
import type { SimulationRun } from "../types/domain";

function monthLabel(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, {
    month: "short",
    year: "2-digit",
  });
}

function download(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function buildCsv(run: SimulationRun): string {
  const lines: string[] = [];
  const r = run.results;
  lines.push("ClimaMed AI Simulation Report (DEMONSTRATION MODE)");
  lines.push(`Run ID,${run.id}`);
  lines.push(`Facility,${r.facility.name} (${r.facility.facility_code})`);
  lines.push(`Scenario,${r.scenario?.name ?? "default"}`);
  lines.push(`Generated,${run.created_at}`);
  lines.push("");
  lines.push("KPIs");
  lines.push(`Projected cases,${r.kpis.total_projected_cases}`);
  lines.push(`Estimated demand units,${r.kpis.total_estimated_demand_units}`);
  lines.push(`Current stock units,${r.kpis.current_total_stock_units}`);
  lines.push(`Stock-out alerts,${r.kpis.stockout_alerts}`);
  lines.push(`Expiry alerts,${r.kpis.expiry_alerts}`);
  lines.push(`Open recommendations,${r.kpis.open_recommendations}`);
  lines.push("");
  lines.push("Month,Projected cases,Lower,Upper,Total demand units");
  r.disease_projection.forEach((p, i) => {
    lines.push(
      `${p.month},${p.projected_cases},${p.lower_bound},${p.upper_bound},${r.demand.totals[i]?.total_units ?? ""}`,
    );
  });
  lines.push("");
  lines.push("Medicine,Product code,Total demand units");
  for (const d of r.demand.per_medicine) {
    lines.push(`${d.generic_name},${d.product_code},${d.total_demand_units}`);
  }
  return lines.join("\n");
}

export function ReportsPage() {
  const { facilityId, run: currentRun, setRun } = useSimulation();
  const [runs, setRuns] = useState<SimulationRun[]>([]);
  const [selected, setSelected] = useState<SimulationRun | null>(null);
  const [loading, setLoading] = useState(false);
  const [openError, setOpenError] = useState<string | null>(null);
  const [cmpA, setCmpA] = useState<number | null>(null);
  const [cmpB, setCmpB] = useState<number | null>(null);
  const [runA, setRunA] = useState<SimulationRun | null>(null);
  const [runB, setRunB] = useState<SimulationRun | null>(null);

  useEffect(() => {
    if (facilityId === null) return;
    setLoading(true);
    fetchRuns(facilityId, 20)
      .then(setRuns)
      .catch(() => setRuns([]))
      .finally(() => setLoading(false));
  }, [facilityId, currentRun?.id]);

  useEffect(() => {
    if (selected === null && currentRun) setSelected(currentRun);
  }, [currentRun, selected]);

  const openRun = async (id: number) => {
    setOpenError(null);
    try {
      const full = await fetchRun(id);
      setSelected(full);
      // Publish the selection to the shared simulation context so the
      // Insight Assistant and data pages answer for this run, not a stale one.
      setRun(full);
    } catch {
      setOpenError(
        `Could not load run #${id}. It may no longer exist — the previous selection is unchanged.`,
      );
    }
  };

  // Scenario comparison: load the two selected runs side by side.
  useEffect(() => {
    if (cmpA === null || cmpB === null || cmpA === cmpB) {
      setRunA(null);
      setRunB(null);
      return;
    }
    let cancelled = false;
    Promise.all([fetchRun(cmpA), fetchRun(cmpB)])
      .then(([a, b]) => {
        if (!cancelled) {
          setRunA(a);
          setRunB(b);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setRunA(null);
          setRunB(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [cmpA, cmpB]);

  // Default comparison pair: the two most recent runs.
  useEffect(() => {
    if (runs.length >= 2 && cmpA === null) {
      setCmpA(runs[0].id);
      setCmpB(runs[1].id);
    }
  }, [runs, cmpA]);

  const csv = useMemo(() => (selected ? buildCsv(selected) : ""), [selected]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reports"
        subtitle="Simulation report generation and export"
        actions={
          selected ? (
            <div className="flex gap-2">
              <button
                onClick={() => download(`climamed-report-run-${selected.id}.csv`, csv, "text/csv")}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Export CSV
              </button>
              <button
                onClick={() =>
                  download(
                    `climamed-run-${selected.id}.json`,
                    JSON.stringify(selected.results, null, 2),
                    "application/json",
                  )
                }
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Export JSON
              </button>
            </div>
          ) : undefined
        }
      />
      <DemoModeBanner />

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-sm font-semibold text-slate-800">Select a simulation run</h2>
        {openError && (
          <p className="mb-3 rounded-md bg-rose-50 px-3 py-2 text-sm text-rose-700">
            {openError}
          </p>
        )}
        {loading ? (
          <p className="text-sm text-slate-500">Loading runs…</p>
        ) : runs.length === 0 ? (
          <p className="text-sm text-slate-500">
            No simulation runs yet — run a simulation from the Simulation Control Centre or Dashboard.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2">Run</th>
                  <th className="px-3 py-2">Created</th>
                  <th className="px-3 py-2 text-right">Horizon</th>
                  <th className="px-3 py-2 text-right">Projected cases</th>
                  <th className="px-3 py-2 text-right">Open recs</th>
                  <th className="px-3 py-2" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {runs.map((r) => (
                  <tr key={r.id} className={selected?.id === r.id ? "bg-brand-50" : ""}>
                    <td className="px-3 py-2 font-medium text-slate-800">#{r.id}</td>
                    <td className="px-3 py-2 text-slate-600">{new Date(r.created_at).toLocaleString()}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{r.horizon_months} mo</td>
                    <td className="px-3 py-2 text-right tabular-nums">{r.results.kpis.total_projected_cases}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{r.results.kpis.open_recommendations}</td>
                    <td className="px-3 py-2 text-right">
                      <button onClick={() => void openRun(r.id)}
                        className="text-xs font-semibold text-brand-700 hover:underline">
                        View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {runs.length >= 2 && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-1 text-sm font-semibold text-slate-800">
            Scenario comparison
          </h2>
          <p className="mb-3 text-xs text-slate-500">
            Side-by-side comparison of two saved simulation runs. Runs share the same facility and observed history; only
            scenario parameters differ.
          </p>
          <div className="mb-4 flex flex-wrap items-center gap-3 text-sm">
            <label className="flex items-center gap-2">
              Run A
              <select
                value={cmpA ?? ""}
                onChange={(e) => setCmpA(Number(e.target.value))}
                className="rounded border border-slate-300 px-2 py-1"
              >
                {runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    #{r.id} — {r.results.scenario?.name ?? "default"} ({new Date(r.created_at).toLocaleDateString()})
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-2">
              Run B
              <select
                value={cmpB ?? ""}
                onChange={(e) => setCmpB(Number(e.target.value))}
                className="rounded border border-slate-300 px-2 py-1"
              >
                {runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    #{r.id} — {r.results.scenario?.name ?? "default"} ({new Date(r.created_at).toLocaleDateString()})
                  </option>
                ))}
              </select>
            </label>
          </div>
          {runA && runB && cmpA !== cmpB ? (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Metric</th>
                    <th className="px-3 py-2">Run A (#{runA.id})</th>
                    <th className="px-3 py-2">Run B (#{runB.id})</th>
                    <th className="px-3 py-2 text-right">Δ (B − A)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(() => {
                    const ka = runA.results.kpis;
                    const kb = runB.results.kpis;
                    const rows: [string, number][] = [
                      ["Projected malaria cases (horizon total)", ka.total_projected_cases],
                      ["Estimated demand (mixed units)", ka.total_estimated_demand_units],
                      ["Current stock (units)", ka.current_total_stock_units],
                      ["Stock-out alerts", ka.stockout_alerts],
                      ["Expiry alerts", ka.expiry_alerts],
                      ["Open recommendations", ka.open_recommendations],
                    ];
                    return rows.map(([label, a]) => {
                      const b =
                        label.startsWith("Projected malaria cases") ? kb.total_projected_cases
                        : label.startsWith("Estimated demand") ? kb.total_estimated_demand_units
                        : label.startsWith("Current stock") ? kb.current_total_stock_units
                        : label.startsWith("Stock-out") ? kb.stockout_alerts
                        : label.startsWith("Expiry") ? kb.expiry_alerts
                        : kb.open_recommendations;
                      const delta = typeof b === "number" ? b - a : 0;
                      return (
                        <tr key={label}>
                          <td className="px-3 py-2 text-slate-600">{label}</td>
                          <td className="px-3 py-2 tabular-nums">{a.toLocaleString()}</td>
                          <td className="px-3 py-2 tabular-nums">{b.toLocaleString()}</td>
                          <td className={`px-3 py-2 text-right tabular-nums ${delta > 0 ? "text-rose-600" : delta < 0 ? "text-emerald-600" : "text-slate-400"}`}>
                            {delta > 0 ? "+" : ""}{delta.toLocaleString()}
                          </td>
                        </tr>
                      );
                    });
                  })()}
                  {/* Per-medicine demand + closing stock comparison */}
                  {(() => {
                    const codesA = new Map(runA.results.demand.per_medicine.map((d) => [d.product_code, d]));
                    const codesB = new Map(runB.results.demand.per_medicine.map((d) => [d.product_code, d]));
                    const codes = [...new Set([...codesA.keys(), ...codesB.keys()])];
                    return codes.map((code) => {
                      const da = codesA.get(code);
                      const db = codesB.get(code);
                      const demandA = da?.total_demand_units ?? 0;
                      const demandB = db?.total_demand_units ?? 0;
                      const stockA = runA.results.inventory.find((i) => i.product_code === code)?.final_projected_stock ?? 0;
                      const stockB = runB.results.inventory.find((i) => i.product_code === code)?.final_projected_stock ?? 0;
                      const unit = da?.inventory_unit ?? db?.inventory_unit ?? "";
                      return (
                        <tr key={code} className="bg-slate-50/60">
                          <td className="px-3 py-2 font-medium text-slate-800" colSpan={4}>
                            {code} — demand: A {demandA} / B {demandB} {unit} · closing stock: A {stockA} / B {stockB} {unit}
                          </td>
                        </tr>
                      );
                    });
                  })()}
                  {/* Stock-out periods per product */}
                  {(() => {
                    const allCodes = [...new Set([
                      ...runA.results.inventory.map((i) => i.product_code),
                      ...runB.results.inventory.map((i) => i.product_code),
                    ])];
                    return allCodes.map((code) => {
                      const sa = runA.results.inventory.find((i) => i.product_code === code)?.stockout_months ?? [];
                      const sb = runB.results.inventory.find((i) => i.product_code === code)?.stockout_months ?? [];
                      const expA = runA.results.inventory.find((i) => i.product_code === code)?.expiry_events.reduce((s, e) => s + e.quantity, 0) ?? 0;
                      const expB = runB.results.inventory.find((i) => i.product_code === code)?.expiry_events.reduce((s, e) => s + e.quantity, 0) ?? 0;
                      return (
                        <tr key={`so-${code}`}>
                          <td className="px-3 py-2 text-slate-600">{code} stock-out months</td>
                          <td className="px-3 py-2 text-xs">{sa.map(monthLabel).join(", ") || "none"}</td>
                          <td className="px-3 py-2 text-xs">{sb.map(monthLabel).join(", ") || "none"}</td>
                          <td className="px-3 py-2 text-right text-xs text-slate-400">expired: A {expA} / B {expB}</td>
                        </tr>
                      );
                    });
                  })()}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-sm text-slate-500">
              {cmpA === cmpB
                ? "Select two different runs to compare."
                : "Select two runs above to compare."}
            </p>
          )}
        </section>
      )}

      {selected && (
        <>
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-800">
                Forecast report — run #{selected.id}
              </h2>
              <StatusPill tone="warning" label="SIMULATED" />
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {selected.results.facility.name} · scenario "{selected.results.scenario?.name ?? "default"}" · generated {new Date(selected.created_at).toLocaleString()}
            </p>
            <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {[
                ["Projected malaria cases (horizon total)", selected.results.kpis.total_projected_cases],
                ["Estimated medicine demand (units)", selected.results.kpis.total_estimated_demand_units],
                ["Current stock (units)", selected.results.kpis.current_total_stock_units],
                ["Stock-out / expiry alerts", `${selected.results.kpis.stockout_alerts} / ${selected.results.kpis.expiry_alerts}`],
              ].map(([label, value]) => (
                <div key={label} className="rounded-lg border border-slate-100 p-3">
                  <div className="text-xs text-slate-500">{label}</div>
                  <div className="mt-1 text-lg font-semibold text-slate-900">{value}</div>
                </div>
              ))}
            </div>
            <div className="mt-4 overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Month</th>
                    <th className="px-3 py-2 text-right">Projected cases</th>
                    <th className="px-3 py-2 text-right">Lower</th>
                    <th className="px-3 py-2 text-right">Upper</th>
                    <th className="px-3 py-2 text-right">Climate factor</th>
                    <th className="px-3 py-2 text-right">Demand units</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {selected.results.disease_projection.map((p, i) => (
                    <tr key={p.month}>
                      <td className="px-3 py-2 font-medium text-slate-800">{monthLabel(p.month)}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{p.projected_cases}</td>
                      <td className="px-3 py-2 text-right tabular-nums text-slate-500">{p.lower_bound}</td>
                      <td className="px-3 py-2 text-right tabular-nums text-slate-500">{p.upper_bound}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{p.climate_factor.toFixed(3)}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{selected.results.demand.totals[i]?.total_units ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-slate-800">Medicine-demand report</h2>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Medicine</th>
                    <th className="px-3 py-2 text-right">Eligibility</th>
                    <th className="px-3 py-2 text-right">Units/course</th>
                    <th className="px-3 py-2 text-right">Total demand units</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {selected.results.demand.per_medicine.map((d) => (
                    <tr key={d.facility_medicine_id}>
                      <td className="px-3 py-2 font-medium text-slate-800">{d.product_code} <span className="text-xs text-slate-500">{d.generic_name}</span></td>
                      <td className="px-3 py-2 text-right tabular-nums">{(d.treatment_eligibility * 100).toFixed(0)}%</td>
                      <td className="px-3 py-2 text-right tabular-nums">{d.units_per_course}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{d.total_demand_units}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-slate-800">Inventory report</h2>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Medicine</th>
                    <th className="px-3 py-2 text-right">Current stock</th>
                    <th className="px-3 py-2 text-right">Safety target</th>
                    <th className="px-3 py-2 text-right">Final projected</th>
                    <th className="px-3 py-2 text-right">Stock-out months</th>
                    <th className="px-3 py-2 text-right">Expiry alerts</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {selected.results.inventory.map((inv) => (
                    <tr key={inv.facility_medicine_id}>
                      <td className="px-3 py-2 font-medium text-slate-800">{inv.product_code}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{inv.current_stock}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{inv.safety_stock_target}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{inv.final_projected_stock}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{inv.stockout_months.map(monthLabel).join(", ") || "—"}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{inv.expiry_alerts.length}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-slate-800">Recommendation report</h2>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Type</th>
                    <th className="px-3 py-2">Title</th>
                    <th className="px-3 py-2 text-right">Suggested qty</th>
                    <th className="px-3 py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {selected.results.recommendations.map((rec) => (
                    <tr key={rec.id}>
                      <td className="px-3 py-2 text-xs">{rec.type}</td>
                      <td className="px-3 py-2 text-slate-700">{rec.title}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{rec.suggested_quantity || "—"}</td>
                      <td className="px-3 py-2 text-xs">{rec.status.replace("_", " ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
