import { useEffect, useMemo, useState } from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { DemoModeBanner } from "../components/DemoModeBanner";
import { PageHeader } from "../components/PageHeader";
import { SimulationGate } from "../components/SimulationGate";
import { useChartTheme } from "../theme/chartTheme";
import { useSimulation } from "../context/SimulationContext";
import { fetchClimateObservations } from "../services/domainService";
import type {
  ClimateObservation,
  DiseaseProjectionPoint,
  SimulationRun,
} from "../types/domain";

function monthLabel(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, {
    month: "short",
    year: "2-digit",
  });
}

function DiseaseChart({ run }: { run: SimulationRun }) {
  const chart = useChartTheme();
  const data = useMemo(() => {
    const hist = run.results.disease_history_monthly.map((h) => ({
      month: monthLabel(h.month),
      observed: h.reported_cases,
    }));
    const proj = run.results.disease_projection.map((p) => ({
      month: monthLabel(p.month),
      observed: null,
      projected: p.projected_cases,
      lower: p.lower_bound,
      upper: p.upper_bound,
    }));
    return [...hist, ...proj];
  }, [run]);

  const uncertainty = run.results.parameters.uncertainty_pct;

  return (
    <div className="h-80">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ left: 0, right: 12, top: 8, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
          <XAxis dataKey="month" tick={{ fontSize: 11, fill: chart.tick }} />
          <YAxis tick={{ fontSize: 11, fill: chart.tick }} width={45} />
          <Tooltip {...chart.tooltip} />
          <Legend />
          <Area dataKey="upper" stroke="none" fill="#f59e0b" fillOpacity={0.15} name="upper bound" />
          <Area dataKey="lower" stroke="none" fill={chart.surface} name=" " />
          <Line type="monotone" dataKey="observed" stroke="#0f766e" strokeWidth={2} dot={false} name="Observed cases" connectNulls={false} />
          <Line type="monotone" dataKey="projected" stroke="#dc2626" strokeWidth={2} strokeDasharray="6 4" dot={{ r: 3 }} name="Projected cases" connectNulls={false} />
        </ComposedChart>
      </ResponsiveContainer>
      <p className="mt-1 text-right text-[11px] text-slate-400">
        Illustrative ±{uncertainty}% widening uncertainty band
      </p>
    </div>
  );
}

interface ClimateMonth {
  month: string;
  rainfall_mm: number | null;
  temperature_c: number | null;
  humidity_pct: number | null;
  kind: "observed" | "projected";
}

function useClimateHistory(facilityId: number | null) {
  const [rows, setRows] = useState<ClimateMonth[]>([]);
  useEffect(() => {
    if (facilityId === null) return;
    let cancelled = false;
    fetchClimateObservations({ facility_id: facilityId, limit: 200 })
      .then((res) => {
        if (cancelled) return;
        const byMonth = new Map<string, { sum: number[]; n: number }>();
        for (const o of res.items as ClimateObservation[]) {
          const key = o.observed_on.slice(0, 7);
          const agg = byMonth.get(key) ?? { sum: [0, 0, 0], n: 0 };
          if (o.rainfall_mm != null) agg.sum[0] += o.rainfall_mm;
          if (o.mean_temperature_c != null) agg.sum[1] += o.mean_temperature_c;
          if (o.relative_humidity_pct != null) agg.sum[2] += o.relative_humidity_pct;
          agg.n += 1;
          byMonth.set(key, agg);
        }
        const out: ClimateMonth[] = [...byMonth.entries()]
          .sort(([a], [b]) => a.localeCompare(b))
          .slice(-24)
          .map(([key, agg]) => ({
            month: `${key}-01`,
            rainfall_mm: agg.n ? Math.round((agg.sum[0] / agg.n) * 10) / 10 : null,
            temperature_c: agg.n ? Math.round((agg.sum[1] / agg.n) * 10) / 10 : null,
            humidity_pct: agg.n ? Math.round((agg.sum[2] / agg.n) * 10) / 10 : null,
            kind: "observed",
          }));
        setRows(out);
      })
      .catch(() => setRows([]));
    return () => {
      cancelled = true;
    };
  }, [facilityId]);
  return rows;
}

function ClimateChart({ run }: { run: SimulationRun }) {
  const chart = useChartTheme();
  const { facilityId } = useSimulation();
  const history = useClimateHistory(facilityId);

  const data = useMemo(() => {
    const hist = history.map((h) => ({
      month: monthLabel(h.month),
      rainfall_mm: h.rainfall_mm,
      temperature_c: h.temperature_c,
      humidity_pct: h.humidity_pct,
    }));
    const proj = run.results.climate_projection.map((p) => ({
      month: monthLabel(p.month),
      rainfall_mm: p.rainfall_mm,
      temperature_c: p.temperature_c,
      humidity_pct: p.humidity_pct,
    }));
    return [...hist, ...proj];
  }, [history, run]);

  return (
    <div className="grid gap-4 lg:grid-cols-3">
      {([
        { key: "rainfall_mm", label: "Rainfall (mm)", color: "#2563eb" },
        { key: "temperature_c", label: "Mean temp (°C)", color: "#dc2626" },
        { key: "humidity_pct", label: "Humidity (%)", color: "#0f766e" },
      ] as const).map((m) => (
        <div key={m.key}>
          <h3 className="mb-1 text-xs font-semibold text-slate-600">{m.label}</h3>
          <div className="h-44">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={data} margin={{ left: 0, right: 4, top: 4, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
                <XAxis dataKey="month" tick={{ fontSize: 9, fill: chart.tick }} interval="preserveStartEnd" />
                <YAxis tick={{ fontSize: 9, fill: chart.tick }} width={32} />
                <Tooltip {...chart.tooltip} />
                <Line type="monotone" dataKey={m.key} stroke={m.color} strokeWidth={2} dot={false} connectNulls={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>
      ))}
      <p className="text-xs text-slate-400 lg:col-span-3">
        Solid = observed climate records · tail = scenario climate
        projection. Projection months are generated from baseline + scenario
        drivers — they are not observed data.
      </p>
    </div>
  );
}

function ProjectionTable({ rows }: { rows: DiseaseProjectionPoint[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
          <tr>
            <th className="px-4 py-2">Month</th>
            <th className="px-4 py-2 text-right">Projected cases</th>
            <th className="px-4 py-2 text-right">Lower bound</th>
            <th className="px-4 py-2 text-right">Upper bound</th>
            <th className="px-4 py-2 text-right">Climate factor</th>
            <th className="px-4 py-2 text-right">Contributions (αR·βT·γH)</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((p) => {
            const c = p.climate_contributions;
            return (
              <tr key={p.month}>
                <td className="px-4 py-2 font-medium text-slate-800">{monthLabel(p.month)}</td>
                <td className="px-4 py-2 text-right tabular-nums">{p.projected_cases}</td>
                <td className="px-4 py-2 text-right tabular-nums text-slate-500">{p.lower_bound}</td>
                <td className="px-4 py-2 text-right tabular-nums text-slate-500">{p.upper_bound}</td>
                <td className="px-4 py-2 text-right tabular-nums">
                  {p.climate_factor.toFixed(3)}
                  {p.factor_was_clamped && (
                    <span className="ml-1 text-[10px] text-amber-600" title={`raw factor ${p.raw_factor}`}>clamped</span>
                  )}
                </td>
                <td className="px-4 py-2 text-right font-mono text-xs text-slate-500">
                  {c ? `${c.rainfall >= 0 ? "+" : ""}${c.rainfall} · ${c.temperature >= 0 ? "+" : ""}${c.temperature} · ${c.humidity >= 0 ? "+" : ""}${c.humidity}` : "—"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function DiseaseForecastPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Disease Forecast"
        subtitle="Monthly malaria case observations and illustrative projections"
      />
      <DemoModeBanner />
      <SimulationGate>
        {(run) => {
          const p = run.results.parameters;
          return (
            <>
              <section data-tour="forecast-chart" className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="mb-1 text-sm font-semibold text-slate-800">
                  Historical vs projected cases
                </h2>
                <p className="mb-4 text-xs text-slate-500">
                  Solid line = observed history · dashed = projected.
                  Baseline cases used: {run.results.derived_baselines.baseline_cases}.
                </p>
                <DiseaseChart run={run} />
              </section>

              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="mb-1 text-sm font-semibold text-slate-800">
                  Climate drivers — observed & projected
                </h2>
                <p className="mb-4 text-xs text-slate-500">
                  Rainfall, temperature and humidity anomalies drive the disease
                  projection formula below.
                </p>
                <ClimateChart run={run} />
              </section>

              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="mb-3 text-sm font-semibold text-slate-800">
                  Projection detail
                </h2>
                <ProjectionTable rows={run.results.disease_projection} />
              </section>

              <section className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900">
                <h2 className="font-semibold">How the projection is calculated</h2>
                <p className="mt-2">
                  <code className="rounded bg-amber-100 px-1.5 py-0.5 text-xs">
                    P_next = P_prev × (1 + αR + βT + γH)
                  </code>
                  <br />
                  clamped to a [0.5, 1.8] monthly factor. B/P_prev = baseline
                  cases ({run.results.derived_baselines.baseline_cases}, mean of
                  recent simulated observations or scenario override) · R/T/H =
                  normalized climate anomalies · α={p.alpha_rainfall}, β=
                  {p.beta_temperature}, γ={p.gamma_humidity} · compounding ={" "}
                  {p.compounding ? "on" : "off"}.
                </p>
                <p className="mt-2 text-xs">
                  This is an illustrative mathematical relationship, not a
                  validated epidemiological model, and does not assert
                  climate-driven malaria causality. The shaded band is an
                  illustrative scenario range, not a statistically calibrated
                  confidence interval.
                </p>
                {run.results.projection_notes && run.results.projection_notes.length > 0 && (
                  <ul className="mt-3 list-disc space-y-1 pl-5 text-xs">
                    {run.results.projection_notes.map((n, i) => (
                      <li key={i}>{n}</li>
                    ))}
                  </ul>
                )}
              </section>
            </>
          );
        }}
      </SimulationGate>
    </div>
  );
}
