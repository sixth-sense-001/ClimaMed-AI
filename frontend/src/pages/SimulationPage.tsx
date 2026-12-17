import { DemoModeBanner } from "../components/DemoModeBanner";
import { PageHeader } from "../components/PageHeader";
import { SimulationControls } from "../components/SimulationControls";

export function SimulationPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Simulation Control Centre"
        subtitle="Adjust climate, disease, demand and inventory assumptions — every run recalculates the full workflow"
      />
      <DemoModeBanner />

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-2 text-sm font-semibold text-slate-800">Scenario controls</h2>
        <p className="mb-4 text-xs text-slate-500">
          Changes are sent as parameter overrides for a single run — they do not
          modify stored observations, batches, or deliveries. Save named
          scenarios to reuse a configuration later.
        </p>
        <SimulationControls />
      </section>

      <section className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900">
        <h2 className="font-semibold">How scenario changes propagate</h2>
        <ol className="mt-2 list-decimal space-y-1 pl-5 text-xs">
          <li>Climate drivers (rainfall multiplier, temperature anomaly, humidity delta) shift projected climate values.</li>
          <li>The disease formula <code className="rounded bg-amber-100 px-1 py-0.5">P_next = P_prev × (1 + αR + βT + γH)</code> produces projected malaria cases.</li>
          <li>Demand <code className="rounded bg-amber-100 px-1 py-0.5">D = P × E × U</code> converts cases to medicine units per product.</li>
          <li>FEFO inventory projection consumes stock month-by-month, applying scenario deliveries and stock adjustments.</li>
          <li>Stock-outs, safety-stock breaches and expiry risks generate traceable recommendations.</li>
        </ol>
        <p className="mt-2 text-xs">
          All relationships are illustrative mathematical assumptions for the
          demonstration — not validated epidemiological or operational models.
        </p>
      </section>
    </div>
  );
}
