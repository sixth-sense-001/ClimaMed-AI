import { useState } from "react";
import { DemoModeBanner } from "../components/DemoModeBanner";
import { PageHeader } from "../components/PageHeader";
import { SimulationGate } from "../components/SimulationGate";
import { StatusPill } from "../components/StatusPill";
import { useSimulation } from "../context/SimulationContext";
import { setRecommendationStatus } from "../services/simulationService";
import type { Recommendation } from "../types/domain";

const SEVERITY_TONE: Record<string, "error" | "warning" | "ok"> = {
  high: "error",
  medium: "warning",
  low: "ok",
};

const STATUS_TONE: Record<string, "error" | "warning" | "ok" | "loading"> = {
  pending_review: "warning",
  approved: "ok",
  rejected: "error",
  deferred: "loading",
};

const TYPE_LABEL: Record<string, string> = {
  STOCKOUT_WARNING: "Stock-out warning",
  REPLENISH: "Replenishment",
  LOW_SAFETY_STOCK: "Low safety stock",
  EXPIRY_RISK: "Expiry risk",
  EXCESS_STOCK: "Excess stock",
};

/** Warnings inform; REPLENISH is the suggested action. */
const ACTION_TYPES = new Set(["REPLENISH"]);

function RecommendationCard({
  rec,
  runId,
  onUpdated,
}: {
  rec: Recommendation;
  runId: number;
  onUpdated: (run: Awaited<ReturnType<typeof setRecommendationStatus>>) => void;
}) {
  const [busy, setBusy] = useState(false);

  const decide = async (status: "approved" | "rejected" | "deferred" | "pending_review") => {
    setBusy(true);
    try {
      const updated = await setRecommendationStatus(runId, rec.id, status);
      onUpdated(updated);
    } finally {
      setBusy(false);
    }
  };

  return (
    <article className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill tone={SEVERITY_TONE[rec.severity] ?? "warning"} label={rec.severity} />
            <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
              {TYPE_LABEL[rec.type] ?? rec.type}
            </span>
            <StatusPill tone={STATUS_TONE[rec.status] ?? "loading"} label={rec.status.split("_").join(" ")} />
          </div>
          <h3 className="mt-2 text-sm font-semibold text-slate-900">{rec.title}</h3>
          <p className="mt-0.5 text-xs text-slate-500">
            {rec.facility_name ?? "Facility"} · {rec.product_code ?? ""}
            {rec.medicine_name ? ` — ${rec.medicine_name}` : ""}
            {rec.inventory_unit ? ` (${rec.inventory_unit})` : ""}
          </p>
        </div>
        {rec.suggested_quantity > 0 && (
          <div className="text-right">
            <div className="text-xs text-slate-500">Suggested qty</div>
            <div className="text-lg font-semibold text-brand-700">
              {rec.suggested_quantity}
              {rec.inventory_unit ? ` ${rec.inventory_unit}` : ""}
            </div>
          </div>
        )}
      </div>
      <p className="mt-2 text-sm text-slate-600">{rec.detail}</p>

      <dl className="mt-3 grid gap-2 rounded-lg bg-slate-50 p-3 text-xs sm:grid-cols-2">
        <div>
          <dt className="font-semibold uppercase tracking-wide text-slate-400">Trigger</dt>
          <dd className="mt-0.5 text-slate-700">{rec.trigger ?? "—"}</dd>
        </div>
        <div>
          <dt className="font-semibold uppercase tracking-wide text-slate-400">Forecast period</dt>
          <dd className="mt-0.5 text-slate-700">{rec.forecast_period ?? "—"}</dd>
        </div>
        <div>
          <dt className="font-semibold uppercase tracking-wide text-slate-400">Projected impact</dt>
          <dd className="mt-0.5 text-slate-700">{rec.projected_impact ?? "—"}</dd>
        </div>
        <div>
          <dt className="font-semibold uppercase tracking-wide text-slate-400">Suggested action</dt>
          <dd className="mt-0.5 text-slate-700">{rec.suggested_action ?? "—"}</dd>
        </div>
      </dl>

      <p className="mt-2 rounded-lg bg-slate-50 px-3 py-2 font-mono text-xs text-slate-600">
        {rec.calculation}
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        {rec.status === "pending_review" ? (
          <>
            <button disabled={busy} onClick={() => void decide("approved")}
              className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50">
              Approve
            </button>
            <button disabled={busy} onClick={() => void decide("rejected")}
              className="rounded-lg border border-rose-300 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-50">
              Reject
            </button>
            <button disabled={busy} onClick={() => void decide("deferred")}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50">
              Defer
            </button>
          </>
        ) : (
          <button disabled={busy} onClick={() => void decide("pending_review")}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50">
            Reopen for review
          </button>
        )}
      </div>
    </article>
  );
}

export function RecommendationsPage() {
  const { setRun } = useSimulation();

  return (
    <div className="space-y-6">
      <PageHeader
        title="Recommendations"
        subtitle="Explainable, human-reviewable advisories derived from the latest simulation run"
      />
      <DemoModeBanner />
      <SimulationGate>
        {(run) => {
          const severityOrder = { high: 0, medium: 1, low: 2 };
          const recs = [...run.results.recommendations].sort(
            (a, b) =>
              (severityOrder[a.severity as keyof typeof severityOrder] ?? 3) -
              (severityOrder[b.severity as keyof typeof severityOrder] ?? 3),
          );
          const warnings = recs.filter((r) => !ACTION_TYPES.has(r.type));
          const actions = recs.filter((r) => ACTION_TYPES.has(r.type));
          const open = recs.filter((r) => r.status === "pending_review");

          const render = (list: Recommendation[], title: string, hint: string) =>
            list.length === 0 ? null : (
              <section>
                <h2 className="mb-1 text-sm font-semibold text-slate-800">{title}</h2>
                <p className="mb-3 text-xs text-slate-500">{hint}</p>
                <div className="space-y-4">
                  {list.map((rec) => (
                    <RecommendationCard
                      key={rec.id}
                      rec={rec}
                      runId={run.id}
                      onUpdated={(updated) => setRun(updated)}
                    />
                  ))}
                </div>
              </section>
            );

          return (
            <>
              <div data-tour="recommendations-list" className="flex flex-wrap gap-3 text-sm">
                <span className="rounded-lg border border-slate-200 bg-white px-3 py-2">
                  {recs.length} total · {open.length} awaiting review
                </span>
                <span className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-slate-500">
                  Decisions are simulation review outcomes only — no orders are placed.
                </span>
              </div>
              {recs.length === 0 ? (
                <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
                  No recommendations generated for this run — projected stock covers demand within the configured assumptions.
                </div>
              ) : (
                <div className="space-y-8">
                  {render(warnings, "Warnings", "Risk signals detected by the simulation — review before acting.")}
                  {render(actions, "Suggested actions", "Replenishment suggestions with calculated quantities.")}
                </div>
              )}
            </>
          );
        }}
      </SimulationGate>
    </div>
  );
}
