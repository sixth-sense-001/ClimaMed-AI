import { useMemo } from "react";
import { Link } from "react-router-dom";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BackendStatusCard } from "../components/BackendStatusCard";
import { DemoModeBanner } from "../components/DemoModeBanner";
import { PageHeader } from "../components/PageHeader";
import { SimulationGate } from "../components/SimulationGate";
import { StatCard } from "../components/StatCard";
import { StatusPill } from "../components/StatusPill";
import { useSimulation } from "../context/SimulationContext";
import { useChartTheme } from "../theme/chartTheme";
import type { UseHealthStatusResult } from "../hooks/useHealthStatus";
import type { SimulationRun } from "../types/domain";

function monthLabel(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleDateString(undefined, { month: "short", year: "2-digit" });
}

function buildDiseaseSeries(run: SimulationRun) {
  const r = run.results;
  const hist = r.disease_history_monthly.map((h) => ({
    month: monthLabel(h.month),
    observed: h.reported_cases,
    projected: null as number | null,
    lower: null as number | null,
    upper: null as number | null,
  }));
  const proj = r.disease_projection.map((p) => ({
    month: monthLabel(p.month),
    observed: null as number | null,
    projected: p.projected_cases,
    lower: p.lower_bound,
    upper: p.upper_bound,
  }));
  return [...hist, ...proj];
}

interface DashboardPageProps {
  health: UseHealthStatusResult;
}

export function DashboardPage({ health }: DashboardPageProps) {
  const { run, runLoading } = useSimulation();
  const chart = useChartTheme();
  const diseaseSeries = useMemo(
    () => (run ? buildDiseaseSeries(run) : []),
    [run],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dashboard"
        subtitle={
          run
            ? `${run.results.facility.name} · scenario "${run.results.scenario?.name ?? "default"}" · horizon ${run.horizon_months} month(s)`
            : "Climate-informed malaria demand & inventory overview"
        }
      />

      <DemoModeBanner />

      <SimulationGate>
        {(r) => {
          const res = r.results;
          const k = res.kpis;
          return (
            <>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <StatCard
                  label="Projected malaria cases"
                  value={k.total_projected_cases.toLocaleString()}
                  hint={`sum over next ${res.horizon_months} month(s)`}
                />
                <StatCard
                  label="Est. medicine demand"
                  value={`${k.total_estimated_demand_units.toLocaleString()} units`}
                  hint="D = cases × eligibility × share × units/course"
                />
                <StatCard
                  label="Current stock"
                  value={`${k.current_total_stock_units.toLocaleString()} units`}
                  hint="across all batches (FEFO)"
                />
                <StatCard
                  label="Alerts"
                  value={`${k.stockout_alerts} stock-out · ${k.expiry_alerts} expiry`}
                  tone={k.stockout_alerts > 0 ? "danger" : k.expiry_alerts > 0 ? "warning" : "success"}
                  hint={`${k.open_recommendations} open recommendation(s)`}
                />
              </div>

              <div className="grid gap-6 lg:grid-cols-3">
                <section data-tour="dashboard-chart" className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-slate-800">
                      Malaria cases — observed vs projected
                    </h2>
                    <Link to="/disease-forecast" className="text-xs font-medium text-brand-700 hover:underline">
                      Details →
                    </Link>
                  </div>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <ComposedChart data={diseaseSeries} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
                        <XAxis dataKey="month" tick={{ fontSize: 11, fill: chart.tick }} />
                        <YAxis tick={{ fontSize: 11, fill: chart.tick }} width={40} />
                        <Tooltip {...chart.tooltip} />
                        <Area dataKey="upper" stroke="none" fill="#f59e0b" fillOpacity={0.15} name="upper bound" />
                        <Area dataKey="lower" stroke="none" fill={chart.surface} fillOpacity={1} name="lower bound" />
                        <Line type="monotone" dataKey="observed" stroke="#0f766e" strokeWidth={2} dot={false} name="Observed" connectNulls={false} />
                        <Line type="monotone" dataKey="projected" stroke="#dc2626" strokeWidth={2} strokeDasharray="6 4" dot={false} name="Projected" connectNulls={false} />
                      </ComposedChart>
                    </ResponsiveContainer>
                  </div>
                </section>

                <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <h2 className="mb-3 text-sm font-semibold text-slate-800">
                    Inventory risk overview
                  </h2>
                  <ul className="space-y-3 text-sm">
                    {res.inventory.map((inv) => (
                      <li key={inv.facility_medicine_id} className="rounded-lg border border-slate-100 p-3">
                        <div className="flex items-center justify-between">
                          <span className="font-medium text-slate-800">{inv.product_code}</span>
                          <StatusPill
                            tone={inv.stockout_months.length > 0 ? "error" : "ok"}
                            label={inv.stockout_months.length > 0 ? "Stock-out risk" : "OK"}
                          />
                        </div>
                        <div className="mt-1 text-xs text-slate-500">
                          stock {inv.current_stock} → projected {inv.final_projected_stock} {inv.inventory_unit}
                          {inv.stockout_months.length > 0 && (
                            <span className="text-rose-600"> · out: {inv.stockout_months.join(", ")}</span>
                          )}
                        </div>
                      </li>
                    ))}
                    {res.recommendations.length === 0 && (
                      <li className="text-slate-500">No open recommendations.</li>
                    )}
                  </ul>
                  <Link to="/recommendations" className="mt-3 inline-block text-xs font-medium text-brand-700 hover:underline">
                    Review recommendations →
                  </Link>
                </section>
              </div>

              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="mb-3 text-sm font-semibold text-slate-800">
                  Recent simulation activity
                </h2>
                <p className="text-sm text-slate-500">
                  Latest run #{r.id} executed {new Date(r.created_at).toLocaleString()} ·{" "}
                  {res.derived_baselines.disease_observations_used} disease and{" "}
                  {res.derived_baselines.climate_observations_used} climate observations used.
                </p>
                <div className="mt-3 grid gap-3 sm:grid-cols-3">
                  {[
                    { to: "/disease-forecast", label: "Disease Forecast" },
                    { to: "/medicine-demand", label: "Medicine Demand" },
                    { to: "/inventory", label: "Inventory" },
                    { to: "/recommendations", label: "Recommendations" },
                    { to: "/reports", label: "Reports" },
                    { to: "/simulation", label: "Simulation Control" },
                  ].map((m) => (
                    <Link key={m.to} to={m.to}
                      className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 hover:border-brand-600/40 hover:bg-brand-50">
                      {m.label}
                    </Link>
                  ))}
                </div>
              </section>
            </>
          );
        }}
      </SimulationGate>

      <BackendStatusCard health={health} />
      {runLoading && <p className="text-xs text-slate-400">Refreshing simulation…</p>}
    </div>
  );
}
