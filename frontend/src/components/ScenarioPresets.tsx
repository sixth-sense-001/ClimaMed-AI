import { useState } from "react";
import { useSimulation } from "../context/SimulationContext";
import type { SimulationParams } from "../types/domain";

interface Preset {
  id: string;
  name: string;
  summary: string;
  /** Parameter overrides applied on top of the default scenario.
   * `null` runs the pure default scenario with no overrides. */
  params: Partial<SimulationParams> | null;
  changes: string[];
}

const PRESETS: Preset[] = [
  {
    id: "baseline",
    name: "Baseline Planning",
    summary: "Default scenario parameters — the reference planning case.",
    params: null,
    changes: [
      "Default climate drivers (rainfall ×1.0, no temperature/humidity anomaly)",
      "Disease coefficients α=0.15, β=0.05, γ=0.10 with compounding",
      "Standard eligibility, coverage and safety-stock assumptions",
    ],
  },
  {
    id: "climate-pressure",
    name: "Increased Climate Pressure",
    summary: "Wetter, warmer, more humid conditions stress the disease model.",
    params: {
      rainfall_multiplier: 1.5,
      temperature_anomaly_c: 1.5,
      humidity_delta_pct: 10.0,
    },
    changes: [
      "Rainfall multiplier 1.0 → 1.5",
      "Temperature anomaly 0 → +1.5 °C",
      "Humidity delta 0 → +10 percentage points",
      "All other parameters stay at baseline",
    ],
  },
  {
    id: "stockout-risk",
    name: "Medicine Stockout Risk",
    summary: "Higher case burden and eligibility tighten supply vs demand.",
    params: {
      baseline_cases: 800,
      treatment_eligibility: 0.75,
      safety_stock_months: 2.0,
    },
    changes: [
      "Baseline cases pinned to 800/month (vs derived history)",
      "Treatment eligibility 60% → 75%",
      "Safety stock target 1 → 2 months of demand",
      "No additional deliveries — stresses existing stock",
    ],
  },
];

export function ScenarioPresets() {
  const { executeRun, runLoading, run } = useSimulation();
  const [activeId, setActiveId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleRun = async (preset: Preset) => {
    setError(null);
    setActiveId(preset.id);
    try {
      const created = await executeRun({
        params_override: preset.params ?? undefined,
        horizon_months: run?.horizon_months ?? 3,
      });
      if (!created) setError("The scenario run failed — see the error above the controls.");
    } finally {
      setActiveId(null);
    }
  };

  return (
    <div className="mb-5">
      <div className="mb-2 flex items-center justify-between">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Prepared scenarios
        </h3>
        <span className="text-[11px] text-slate-400">
          Illustrative — each run uses the existing simulation engine
        </span>
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        {PRESETS.map((p) => (
          <div
            key={p.id}
            className="flex flex-col rounded-lg border border-slate-200 bg-slate-50/60 p-3"
          >
            <div className="text-sm font-semibold text-slate-800">{p.name}</div>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-200">{p.summary}</p>
            <ul className="mt-2 flex-1 space-y-1 text-[11px] text-slate-500">
              {p.changes.map((c) => (
                <li key={c} className="flex gap-1.5">
                  <span className="text-brand-600">•</span>
                  {c}
                </li>
              ))}
            </ul>
            <button
              type="button"
              onClick={() => void handleRun(p)}
              disabled={runLoading || activeId !== null}
              className="mt-3 rounded-lg border border-brand-600 px-3 py-1.5 text-xs font-semibold text-brand-700 transition hover:bg-brand-50 disabled:opacity-50"
            >
              {activeId === p.id ? "Running…" : `Run ${p.name}`}
            </button>
          </div>
        ))}
      </div>
      {error && <p className="mt-2 text-xs text-rose-600">{error}</p>}
    </div>
  );
}
