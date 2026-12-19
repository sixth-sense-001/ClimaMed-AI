import { useState } from "react";
import { DemoModeBanner } from "../components/DemoModeBanner";
import { PageHeader } from "../components/PageHeader";
import { ScenarioPresets } from "../components/ScenarioPresets";
import { SimulationControls } from "../components/SimulationControls";
import { useSimulation } from "../context/SimulationContext";

export function SimulationPage() {
  const { resetDemo, runLoading, facility } = useSimulation();
  const [resetting, setResetting] = useState(false);
  const [resetMsg, setResetMsg] = useState<string | null>(null);

  const handleReset = async () => {
    if (
      !window.confirm(
        "Reset the demo workspace? This deletes all saved simulation runs and custom scenarios for the selected facility, then runs a fresh baseline simulation. Seeded facility, inventory and observation data is not affected.",
      )
    ) {
      return;
    }
    setResetting(true);
    setResetMsg(null);
    const fresh = await resetDemo();
    setResetMsg(
      fresh
        ? `Reset complete — new baseline run #${fresh.id} is now selected.`
        : "Reset failed — see the error message above the controls.",
    );
    setResetting(false);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Simulation Control Centre"
        subtitle="Adjust climate, disease, demand and inventory assumptions — every run recalculates the full workflow"
        actions={
          <button
            type="button"
            onClick={() => void handleReset()}
            disabled={runLoading || resetting}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:bg-slate-100 disabled:opacity-50"
            title="Delete saved runs and custom scenarios for this facility, then re-run the baseline"
          >
            {resetting ? "Resetting…" : "↺ Reset to baseline"}
          </button>
        }
      />
      <DemoModeBanner />
      {resetMsg && (
        <p className="rounded-lg border border-brand-300 bg-brand-50 px-4 py-2 text-sm text-brand-900">
          {resetMsg}
        </p>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-2 text-sm font-semibold text-slate-800">Prepared scenarios</h2>
        <p className="mb-4 text-xs text-slate-500">
          One-click illustrative scenarios for {facility?.name ?? "the selected facility"}.
          Each executes a new persisted run through the standard engine — your
          previous runs remain in Reports history, and “Baseline Planning”
          always returns to the default configuration.
        </p>
        <ScenarioPresets />
      </section>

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
