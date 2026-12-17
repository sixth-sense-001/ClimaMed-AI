import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { DemoModeBanner } from "../components/DemoModeBanner";
import { PageHeader } from "../components/PageHeader";
import { SimulationGate } from "../components/SimulationGate";
import { StatusPill } from "../components/StatusPill";
import type { InventorySeries, SimulationRun } from "../types/domain";

function monthLabel(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, {
    month: "short",
    year: "2-digit",
  });
}

function ProjectionChart({ inv }: { inv: InventorySeries }) {
  const data = useMemo(
    () =>
      inv.monthly_projection.map((m) => ({
        month: monthLabel(m.month),
        end_stock: m.end_stock,
        demand: m.demand_units,
        unmet: m.unmet_units,
        incoming: m.incoming_units,
      })),
    [inv],
  );
  return (
    <div className="h-60">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="month" tick={{ fontSize: 11 }} />
          <YAxis tick={{ fontSize: 11 }} width={45} />
          <Tooltip />
          <Legend />
          <Line type="monotone" dataKey="end_stock" stroke="#0f766e" strokeWidth={2} name="End-of-month stock" dot={false} />
          <Line type="monotone" dataKey="demand" stroke="#b45309" strokeWidth={2} strokeDasharray="5 4" name="Demand" dot={false} />
          <Line type="monotone" dataKey="unmet" stroke="#dc2626" strokeWidth={2} name="Unmet demand" dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

function DemandChart({ run }: { run: SimulationRun }) {
  const data = useMemo(() => {
    const byMonth = new Map<string, Record<string, number | string>>();
    for (const d of run.results.demand.per_medicine) {
      for (const m of d.monthly_demand) {
        const row = byMonth.get(m.month) ?? { month: monthLabel(m.month) };
        row[d.product_code] = m.demand_units;
        byMonth.set(m.month, row);
      }
    }
    return [...byMonth.values()].sort((a, b) =>
      String(a.month).localeCompare(String(b.month)),
    );
  }, [run]);
  const codes = run.results.demand.per_medicine.map((d) => d.product_code);
  const colors = ["#0f766e", "#7c3aed"];
  return (
    <div className="h-56">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="month" tick={{ fontSize: 11 }} />
          <YAxis tick={{ fontSize: 11 }} width={45} />
          <Tooltip />
          <Legend />
          {codes.map((c, i) => (
            <Bar key={c} dataKey={c} name={c} fill={colors[i % colors.length]} radius={[3, 3, 0, 0]} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function InventoryPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Inventory Management"
        subtitle="Stock, batches (FEFO), deliveries and projected stock levels — all simulated"
      />
      <DemoModeBanner />
      <SimulationGate>
        {(run) => (
          <>
            {run.results.inventory.map((inv) => (
              <section key={inv.facility_medicine_id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-sm font-semibold text-slate-800">
                      {inv.product_code}
                      <span className="ml-2 text-xs font-normal text-slate-500">{inv.generic_name}</span>
                    </h2>
                    <p className="text-xs text-slate-500">
                      current stock {inv.current_stock} {inv.inventory_unit} · safety target {inv.safety_stock_target} {inv.inventory_unit} · avg monthly demand {inv.avg_monthly_demand} {inv.inventory_unit}
                      {inv.pending_on_order_units > 0 && (
                        <span className="text-slate-400"> · on order (not counted): {inv.pending_on_order_units} {inv.inventory_unit}</span>
                      )}
                    </p>
                  </div>
                  <StatusPill
                    tone={inv.stockout_months.length > 0 ? "error" : "ok"}
                    label={inv.stockout_months.length > 0 ? `Stock-out: ${inv.stockout_months.map(monthLabel).join(", ")}` : "No stock-out"}
                  />
                </div>

                <ProjectionChart inv={inv} />

                <div className="mt-4 grid gap-4 lg:grid-cols-2">
                  <div>
                    <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Batches (FEFO order)
                    </h3>
                    <div className="overflow-x-auto">
                      <table className="min-w-full divide-y divide-slate-200 text-sm">
                        <thead className="bg-slate-50 text-left text-xs text-slate-500">
                          <tr>
                            <th className="px-3 py-2">Batch</th>
                            <th className="px-3 py-2 text-right">Remaining</th>
                            <th className="px-3 py-2">Expiry</th>
                            <th className="px-3 py-2">Source</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {inv.fefo_order.map((b) => (
                            <tr key={b.batch_number + b.expiry_date}>
                              <td className="px-3 py-2 font-mono text-xs">{b.batch_number}</td>
                              <td className="px-3 py-2 text-right tabular-nums">{b.quantity_remaining}</td>
                              <td className="px-3 py-2 text-xs text-slate-600">{b.expiry_date}</td>
                              <td className="px-3 py-2">
                                <StatusPill tone={b.is_virtual ? "warning" : "ok"} label={b.is_virtual ? "Scenario/virtual" : "Recorded"} />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {inv.expiry_alerts.length > 0 && (
                      <div className="mt-3">
                        <h4 className="mb-1 text-xs font-semibold text-amber-700">Expiry alerts</h4>
                        <ul className="space-y-1 text-xs text-slate-600">
                          {inv.expiry_alerts.map((a) => (
                            <li key={`${a.batch_number}-${a.expiry_date}`}>
                              Batch {a.batch_number} expires {a.expiry_date} —{" "}
                              {a.quantity_at_risk} units at risk.
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {inv.expiry_events.length > 0 && (
                      <div className="mt-3">
                        <h4 className="mb-1 text-xs font-semibold text-rose-700">Projected write-offs</h4>
                        <ul className="space-y-1 text-xs text-slate-600">
                          {inv.expiry_events.map((e, i) => (
                            <li key={i}>
                              {monthLabel(e.month)}: batch {e.batch_number} written off —{" "}
                              {e.quantity} {inv.inventory_unit} (expired {e.expiry_date}).
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                  <div>
                    <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Monthly projection (FEFO)
                    </h3>
                    <p className="mb-2 text-[11px] text-slate-400">
                      Conservation: end = opening + incoming − expired − fulfilled.
                      Unmet demand is recorded but never deducted from stock.
                    </p>
                    <div className="overflow-x-auto">
                      <table className="min-w-full divide-y divide-slate-200 text-sm">
                        <thead className="bg-slate-50 text-left text-xs text-slate-500">
                          <tr>
                            <th className="px-3 py-2">Month</th>
                            <th className="px-3 py-2 text-right">Opening</th>
                            <th className="px-3 py-2 text-right">Incoming</th>
                            <th className="px-3 py-2 text-right">Expired</th>
                            <th className="px-3 py-2 text-right">Demand</th>
                            <th className="px-3 py-2 text-right">Fulfilled</th>
                            <th className="px-3 py-2 text-right">Unmet</th>
                            <th className="px-3 py-2 text-right">End</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {inv.monthly_projection.map((m) => (
                            <tr key={m.month} className={m.unmet_units > 0 ? "bg-rose-50" : ""}>
                              <td className="px-3 py-2 font-medium text-slate-800">{monthLabel(m.month)}</td>
                              <td className="px-3 py-2 text-right tabular-nums">{m.opening_stock}</td>
                              <td className="px-3 py-2 text-right tabular-nums">{m.incoming_units}</td>
                              <td className="px-3 py-2 text-right tabular-nums">{m.expired_units}</td>
                              <td className="px-3 py-2 text-right tabular-nums">{m.demand_units}</td>
                              <td className="px-3 py-2 text-right tabular-nums">{m.fulfilled_units}</td>
                              <td className={`px-3 py-2 text-right tabular-nums ${m.unmet_units > 0 ? "font-semibold text-rose-600" : ""}`}>{m.unmet_units}</td>
                              <td className="px-3 py-2 text-right tabular-nums font-medium">{m.end_stock}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <p className="mt-2 text-[11px] text-slate-400">
                      All quantities in {inv.inventory_unit}. {inv.expiry_convention}
                    </p>
                  </div>
                </div>
              </section>
            ))}

            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-semibold text-slate-800">Demand per medicine (simulated)</h2>
              <DemandChart run={run} />
            </section>
          </>
        )}
      </SimulationGate>
    </div>
  );
}
