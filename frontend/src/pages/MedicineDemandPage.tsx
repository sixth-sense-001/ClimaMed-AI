import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { DemoModeBanner } from "../components/DemoModeBanner";
import { PageHeader } from "../components/PageHeader";
import { SimulationGate } from "../components/SimulationGate";
import { useChartTheme } from "../theme/chartTheme";
import type { SimulationRun } from "../types/domain";

function monthLabel(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, {
    month: "short",
    year: "2-digit",
  });
}

function DemandChart({ run }: { run: SimulationRun }) {
  const chart = useChartTheme();
  const { data, codes, colors } = useMemo(() => {
    const byMonth = new Map<string, Record<string, number | string>>();
    for (const t of run.results.demand.totals) {
      byMonth.set(t.month, {
        month: monthLabel(t.month),
        cases: t.projected_cases,
      });
    }
    for (const d of run.results.demand.per_medicine) {
      for (const m of d.monthly_demand) {
        const row = byMonth.get(m.month);
        if (row) row[d.product_code] = m.demand_units;
      }
    }
    const rows = [...byMonth.values()].sort((a, b) =>
      String(a.month).localeCompare(String(b.month)),
    );
    return {
      data: rows,
      codes: run.results.demand.per_medicine.map((d) => d.product_code),
      colors: ["#0f766e", "#7c3aed", "#b45309"],
    };
  }, [run]);

  return (
    <div className="h-72">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
          <XAxis dataKey="month" tick={{ fontSize: 11, fill: chart.tick }} />
          <YAxis tick={{ fontSize: 11, fill: chart.tick }} width={45} />
          <Tooltip {...chart.tooltip} />
          <Legend />
          {codes.map((c, i) => (
            <Bar key={c} dataKey={c} name={`${c} units`} fill={colors[i % colors.length]} radius={[3, 3, 0, 0]} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function MedicineDemandPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Medicine Demand"
        subtitle="Estimated ACT requirements derived from projected malaria cases"
      />
      <DemoModeBanner />
      <SimulationGate>
        {(run) => {
          const p = run.results.parameters;
          const perMedicine = run.results.demand.per_medicine;
          return (
            <>
              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="mb-1 text-sm font-semibold text-slate-800">
                  Demand trend
                </h2>
                <p className="mb-4 text-xs text-slate-500">
                  Monthly required units per medicine.
                </p>
                <DemandChart run={run} />
              </section>

              <section data-tour="demand-table" className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="mb-3 text-sm font-semibold text-slate-800">
                  Demand calculation per medicine
                </h2>
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-slate-200 text-sm">
                    <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                      <tr>
                        <th className="px-4 py-2">Medicine</th>
                        <th className="px-4 py-2 text-right">Alloc. share (A)</th>
                        <th className="px-4 py-2 text-right">Eligibility (E)</th>
                        <th className="px-4 py-2 text-right">Units/course (U)</th>
                        <th className="px-4 py-2 text-right">Total cases</th>
                        <th className="px-4 py-2 text-right">Allocated cases</th>
                        <th className="px-4 py-2 text-right">Total units (D)</th>
                        <th className="px-4 py-2 text-right">Unit</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {perMedicine.map((d) => {
                        const totalCases = d.monthly_demand.reduce(
                          (s, m) => s + (m.projected_cases ?? 0), 0,
                        );
                        const allocatedCases = d.monthly_demand.reduce(
                          (s, m) => s + (m.eligible_cases ?? 0), 0,
                        );
                        return (
                          <tr key={d.facility_medicine_id}>
                            <td className="px-4 py-2">
                              <span className="font-medium text-slate-800">{d.product_code}</span>
                              <span className="ml-2 text-xs text-slate-500">{d.generic_name}</span>
                            </td>
                            <td className="px-4 py-2 text-right tabular-nums">{(d.allocation_share * 100).toFixed(1)}%</td>
                            <td className="px-4 py-2 text-right tabular-nums">{(d.treatment_eligibility * 100).toFixed(0)}%</td>
                            <td className="px-4 py-2 text-right tabular-nums">{d.units_per_course}</td>
                            <td className="px-4 py-2 text-right tabular-nums">{Math.round(totalCases)}</td>
                            <td className="px-4 py-2 text-right tabular-nums">{Math.round(allocatedCases * 10) / 10}</td>
                            <td className="px-4 py-2 text-right font-semibold tabular-nums text-brand-700">{d.total_demand_units}</td>
                            <td className="px-4 py-2 text-right text-xs text-slate-500">{d.inventory_unit}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="mt-3 overflow-x-auto">
                  <table className="min-w-full divide-y divide-slate-200 text-sm">
                    <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                      <tr>
                        <th className="px-4 py-2">Month</th>
                        <th className="px-4 py-2 text-right">Projected cases</th>
                        <th className="px-4 py-2 text-right">Total units</th>
                        <th className="px-4 py-2 text-right">Unit</th>
                        {perMedicine.map((d) => (
                          <th key={d.facility_medicine_id} className="px-4 py-2 text-right">{d.product_code}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {run.results.demand.totals.map((t, i) => (
                        <tr key={t.month}>
                          <td className="px-4 py-2 font-medium text-slate-800">{monthLabel(t.month)}</td>
                          <td className="px-4 py-2 text-right tabular-nums">{t.projected_cases}</td>
                          <td className="px-4 py-2 text-right tabular-nums font-medium">{t.total_units}</td>
                          <td className="px-4 py-2 text-right text-xs text-slate-500">mixed*</td>
                          {perMedicine.map((d) => (
                            <td key={d.facility_medicine_id} className="px-4 py-2 text-right tabular-nums">
                              {d.monthly_demand[i]?.demand_units ?? "—"}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900">
                <h2 className="font-semibold">How demand is calculated</h2>
                <p className="mt-2">
                  <code className="rounded bg-amber-100 px-1.5 py-0.5 text-xs">D_i = P × E_i × A_i × U_i</code>
                  <br />
                  P = projected cases · E = treatment eligibility (default{" "}
                  {(p.treatment_eligibility * 100).toFixed(0)}%) · A = allocation
                  share of the eligible pool per product (auto-equal split unless
                  configured in Simulation Control) · U = units per course in
                  that product's inventory unit (default {p.units_per_course}).
                </p>
                <p className="mt-2 text-xs">
                  Allocation shares partition the eligible patient pool so
                  alternative ACT products never double-count the same cases;
                  the engine rejects configurations whose shares exceed 100%.
                  Demand may be fractional; physical stock is consumed in the
                  medicine's configured inventory unit. E/U are illustrative
                  demo assumptions — not clinical protocols or validated dosing
                  guidance. *Totals mix products with different inventory units
                  and are shown for orientation only.
                </p>
              </section>
            </>
          );
        }}
      </SimulationGate>
    </div>
  );
}
