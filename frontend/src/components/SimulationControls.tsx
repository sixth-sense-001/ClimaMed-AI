import { useEffect, useMemo, useState } from "react";
import { fetchFacilityMedicines } from "../services/domainService";
import { createScenario } from "../services/simulationService";
import { useSimulation } from "../context/SimulationContext";
import type {
  FacilityMedicine,
  SimulationParams,
} from "../types/domain";

const DEFAULT_PARAMS: SimulationParams = {
  rainfall_multiplier: 1.0,
  temperature_anomaly_c: 0.0,
  humidity_delta_pct: 0.0,
  alpha_rainfall: 0.15,
  beta_temperature: 0.05,
  gamma_humidity: 0.10,
  baseline_cases: null,
  compounding: true,
  treatment_eligibility: 0.6,
  units_per_course: 2,
  medicine_assumptions: {},
  safety_stock_months: 1.0,
  excess_coverage_months: 6.0,
  expiry_warning_days: 90,
  uncertainty_pct: 15.0,
  incoming_deliveries: [],
  inventory_adjustments: [],
};

interface SliderProps {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (v: number) => void;
  format?: (v: number) => string;
  hint?: string;
}

function Slider({ label, value, min, max, step, onChange, format, hint }: SliderProps) {
  return (
    <label className="block">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-slate-700">{label}</span>
        <span className="font-mono text-slate-600">
          {format ? format(value) : value}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="mt-1 w-full accent-brand-600"
      />
      {hint && <div className="text-[11px] text-slate-400">{hint}</div>}
    </label>
  );
}

interface SimulationControlsProps {
  compact?: boolean;
}

export function SimulationControls({ compact = false }: SimulationControlsProps) {
  const { facilityId, executeRun, runLoading, scenarios, run, refreshScenarios } = useSimulation();
  const [params, setParams] = useState<SimulationParams>(DEFAULT_PARAMS);
  const [horizon, setHorizon] = useState(3);
  const [links, setLinks] = useState<FacilityMedicine[]>([]);
  const [deliveryQty, setDeliveryQty] = useState<Record<number, number>>({});
  const [deliveryMonth, setDeliveryMonth] = useState<Record<number, number>>({});
  const [adjustDelta, setAdjustDelta] = useState<Record<number, number>>({});
  const [allocShare, setAllocShare] = useState<Record<number, number | null>>({});
  const [saveName, setSaveName] = useState("");
  const [saveMsg, setSaveMsg] = useState<string | null>(null);

  useEffect(() => {
    if (run?.results.parameters) {
      const p = { ...DEFAULT_PARAMS, ...run.results.parameters };
      setParams(p);
      setHorizon(run.horizon_months);
      const shares: Record<number, number | null> = {};
      for (const [k, v] of Object.entries(p.medicine_assumptions ?? {})) {
        shares[Number(k)] = v.allocation_share ?? null;
      }
      setAllocShare(shares);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run?.id]);

  useEffect(() => {
    if (facilityId === null) return;
    fetchFacilityMedicines({ facility_id: facilityId, limit: 100 })
      .then((res) => setLinks(res.items.filter((l) => l.is_active)))
      .catch(() => setLinks([]));
  }, [facilityId]);

  const set = <K extends keyof SimulationParams>(
    key: K,
    value: SimulationParams[K],
  ) => setParams((p) => ({ ...p, [key]: value }));

  const buildOverrides = useMemo<Partial<SimulationParams>>(() => {
    const incoming_deliveries = links
      .filter((l) => (deliveryQty[l.id] ?? 0) > 0)
      .map((l) => ({
        facility_medicine_id: l.id,
        quantity: deliveryQty[l.id],
        month_offset: deliveryMonth[l.id] ?? 1,
      }));
    const inventory_adjustments = links
      .filter((l) => (adjustDelta[l.id] ?? 0) !== 0)
      .map((l) => ({
        facility_medicine_id: l.id,
        delta_units: adjustDelta[l.id],
      }));
    // Per-medicine demand assumptions: allocation shares partition the
    // eligible patient pool (must sum to <= 100%; unset shares split the
    // remainder equally). E/U snapshot the current global sliders.
    const medicine_assumptions: SimulationParams["medicine_assumptions"] = {};
    for (const l of links) {
      const share = allocShare[l.id];
      if (share !== undefined && share !== null) {
        medicine_assumptions[String(l.id)] = {
          treatment_eligibility: params.treatment_eligibility,
          units_per_course: params.units_per_course,
          allocation_share: share,
        };
      }
    }
    return {
      ...params,
      medicine_assumptions,
      incoming_deliveries,
      inventory_adjustments,
    };
  }, [params, links, deliveryQty, deliveryMonth, adjustDelta, allocShare]);

  const handleRun = async () => {
    setSaveMsg(null);
    await executeRun({ params_override: buildOverrides, horizon_months: horizon });
  };

  const handleSaveScenario = async () => {
    if (!saveName.trim()) {
      setSaveMsg("Enter a scenario name first.");
      return;
    }
    try {
      const name = saveName.trim();
      const created = await createScenario({
        name,
        description: "Saved from Simulation Control Centre.",
        params: buildOverrides as SimulationParams,
      });
      // Execute the saved scenario so Reports and comparisons can reference
      // it by name; the stored params are exactly what was just saved.
      const savedRun = await executeRun({
        scenario_id: created.id,
        horizon_months: horizon,
      });
      void refreshScenarios();
      setSaveMsg(
        savedRun
          ? `Scenario "${name}" saved — run #${savedRun.id} recorded under this name.`
          : `Scenario "${name}" saved (run failed — see error above).`,
      );
      setSaveName("");
    } catch {
      setSaveMsg("Failed to save scenario.");
    }
  };

  const grid = compact ? "grid-cols-1" : "grid-cols-1 md:grid-cols-2 xl:grid-cols-3";

  return (
    <div className="space-y-5">
      <div className={`grid gap-4 ${grid}`}>
        <section className="rounded-xl border border-slate-200 bg-white p-4">
          <h3 className="mb-3 text-sm font-semibold text-slate-800">
            Climate scenario drivers
          </h3>
          <div className="space-y-3">
            <Slider label="Rainfall multiplier" value={params.rainfall_multiplier}
              min={0} max={2.5} step={0.1} onChange={(v) => set("rainfall_multiplier", v)}
              format={(v) => `${v.toFixed(1)}×`} hint="Scales projected rainfall vs. baseline" />
            <Slider label="Temperature anomaly (°C)" value={params.temperature_anomaly_c}
              min={-5} max={5} step={0.5} onChange={(v) => set("temperature_anomaly_c", v)}
              format={(v) => `${v > 0 ? "+" : ""}${v.toFixed(1)}°C`} />
            <Slider label="Humidity delta (%)" value={params.humidity_delta_pct}
              min={-30} max={30} step={1} onChange={(v) => set("humidity_delta_pct", v)}
              format={(v) => `${v > 0 ? "+" : ""}${v.toFixed(0)}%`} />
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-4">
          <h3 className="mb-3 text-sm font-semibold text-slate-800">
            Disease projection coefficients <span className="font-normal text-slate-400">(illustrative)</span>
          </h3>
          <div className="space-y-3">
            <Slider label="α — rainfall weight" value={params.alpha_rainfall}
              min={-0.5} max={0.8} step={0.05} onChange={(v) => set("alpha_rainfall", v)}
              format={(v) => v.toFixed(2)} />
            <Slider label="β — temperature weight" value={params.beta_temperature}
              min={-0.5} max={0.8} step={0.05} onChange={(v) => set("beta_temperature", v)}
              format={(v) => v.toFixed(2)} />
            <Slider label="γ — humidity weight" value={params.gamma_humidity}
              min={-0.5} max={0.8} step={0.05} onChange={(v) => set("gamma_humidity", v)}
              format={(v) => v.toFixed(2)} />
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input type="checkbox" checked={params.compounding}
                onChange={(e) => set("compounding", e.target.checked)}
                className="accent-brand-600" />
              Compound monthly (P grows month over month)
            </label>
            <label className="block">
              <span className="text-xs font-medium text-slate-700">
                Baseline cases override (blank = auto from history)
              </span>
              <input type="number" min={0} value={params.baseline_cases ?? ""}
                onChange={(e) =>
                  set("baseline_cases", e.target.value === "" ? null : Number(e.target.value))
                }
                className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </label>
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-4">
          <h3 className="mb-3 text-sm font-semibold text-slate-800">
            Demand &amp; inventory assumptions
          </h3>
          <div className="space-y-3">
            <Slider label="Treatment eligibility (E)" value={params.treatment_eligibility}
              min={0} max={1} step={0.05} onChange={(v) => set("treatment_eligibility", v)}
              format={(v) => `${Math.round(v * 100)}%`} hint="Share of cases assumed ACT-eligible" />
            <Slider label="Units per course (U)" value={params.units_per_course}
              min={1} max={10} step={1} onChange={(v) => set("units_per_course", v)} />
            <Slider label="Uncertainty band ±" value={params.uncertainty_pct}
              min={0} max={40} step={1} onChange={(v) => set("uncertainty_pct", v)}
              format={(v) => `±${v}%`} />
            <Slider label="Safety stock (months of demand)" value={params.safety_stock_months}
              min={0} max={6} step={0.25} onChange={(v) => set("safety_stock_months", v)}
              format={(v) => `${v.toFixed(2)} mo`} />
            <Slider label="Excess coverage threshold" value={params.excess_coverage_months}
              min={2} max={12} step={1} onChange={(v) => set("excess_coverage_months", v)}
              format={(v) => `${v.toFixed(0)} mo`} />
            <Slider label="Expiry warning window" value={params.expiry_warning_days}
              min={30} max={365} step={15} onChange={(v) => set("expiry_warning_days", v)}
              format={(v) => `${v} days`} />
          </div>
        </section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-4">
        <h3 className="mb-1 text-sm font-semibold text-slate-800">
          Demand allocation &amp; inventory overrides
        </h3>
        <p className="mb-3 text-xs text-slate-500">
          Allocation shares partition the eligible patient pool across ACT
          products (must total ≤ 100%; blank = auto-split of the remainder) —
          this prevents double-counting patients. Delivery/stock adjustments
          apply to this run only and never modify stored records.
        </p>
        {links.length === 0 ? (
          <p className="text-sm text-slate-500">No active facility-medicine links.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs uppercase text-slate-500">
                  <th className="py-1 pr-3">Medicine</th>
                  <th className="py-1 pr-3">Alloc. share %</th>
                  <th className="py-1 pr-3">Incoming units</th>
                  <th className="py-1 pr-3">Arrival month</th>
                  <th className="py-1">Stock adjustment (±units)</th>
                </tr>
              </thead>
              <tbody>
                {links.map((l) => (
                  <tr key={l.id} className="border-t border-slate-100">
                    <td className="py-1.5 pr-3 font-medium text-slate-800">
                      FM-{l.id}
                    </td>
                    <td className="py-1.5 pr-3">
                      <input type="number" min={0} max={100}
                        value={allocShare[l.id] === null || allocShare[l.id] === undefined ? "" : Math.round((allocShare[l.id] as number) * 1000) / 10}
                        placeholder="auto"
                        onChange={(e) =>
                          setAllocShare((m) => ({
                            ...m,
                            [l.id]: e.target.value === "" ? null : Number(e.target.value) / 100,
                          }))
                        }
                        className="w-20 rounded border border-slate-300 px-2 py-1" />
                    </td>
                    <td className="py-1.5 pr-3">
                      <input type="number" min={0} value={deliveryQty[l.id] ?? 0}
                        onChange={(e) =>
                          setDeliveryQty((m) => ({ ...m, [l.id]: Number(e.target.value) }))
                        }
                        className="w-24 rounded border border-slate-300 px-2 py-1" />
                    </td>
                    <td className="py-1.5 pr-3">
                      <input type="number" min={1} max={12} value={deliveryMonth[l.id] ?? 1}
                        onChange={(e) =>
                          setDeliveryMonth((m) => ({ ...m, [l.id]: Number(e.target.value) }))
                        }
                        className="w-20 rounded border border-slate-300 px-2 py-1" />
                    </td>
                    <td className="py-1.5">
                      <input type="number" value={adjustDelta[l.id] ?? 0}
                        onChange={(e) =>
                          setAdjustDelta((m) => ({ ...m, [l.id]: Number(e.target.value) }))
                        }
                        className="w-24 rounded border border-slate-300 px-2 py-1" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-sm text-slate-700">
          Horizon
          <select value={horizon} onChange={(e) => setHorizon(Number(e.target.value))}
            className="rounded border border-slate-300 px-2 py-1.5">
            {[1, 2, 3, 4, 6].map((h) => (
              <option key={h} value={h}>{h} month{h > 1 ? "s" : ""}</option>
            ))}
          </select>
        </label>
        <button
          onClick={handleRun}
          disabled={runLoading || facilityId === null}
          className="rounded-lg bg-brand-600 px-5 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
        >
          {runLoading ? "Running…" : "Run simulation"}
        </button>
        <div className="flex items-center gap-2">
          <input value={saveName} onChange={(e) => setSaveName(e.target.value)}
            placeholder="Scenario name"
            className="w-44 rounded border border-slate-300 px-2 py-1.5 text-sm" />
          <button onClick={handleSaveScenario}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-50">
            Save scenario
          </button>
          {saveMsg && <span className="text-xs text-slate-500">{saveMsg}</span>}
          {scenarios.length > 0 && (
            <span className="text-xs text-slate-400">
              {scenarios.length} saved scenario{scenarios.length > 1 ? "s" : ""}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
