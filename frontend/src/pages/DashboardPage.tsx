import { Link } from "react-router-dom";
import { BackendStatusCard } from "../components/BackendStatusCard";
import type { UseHealthStatusResult } from "../hooks/useHealthStatus";

const WORKFLOW_STAGES = [
  {
    step: "1",
    title: "Disease Forecasting",
    path: "/disease-forecast",
    status: "Scheduled for later phase",
    description:
      "Forecast malaria trends using historical disease surveillance and climate observations.",
  },
  {
    step: "2",
    title: "Medicine Demand Translation",
    path: "/medicine-demand",
    status: "Scheduled for later phase",
    description:
      "Compare disease-informed antimalarial demand against conventional consumption baselines.",
  },
  {
    step: "3",
    title: "Inventory Risk Analysis",
    path: "/inventory",
    status: "Scheduled for later phase",
    description:
      "Track stock-out, excess-stock, and batch expiry risks across antimalarial inventories.",
  },
  {
    step: "4",
    title: "Explainable Recommendations",
    path: "/recommendations",
    status: "Scheduled for later phase",
    description:
      "Present transparent, reviewable supply advisories for human decision-makers.",
  },
];

interface DashboardPageProps {
  health: UseHealthStatusResult;
}

export function DashboardPage({ health }: DashboardPageProps) {
  return (
    <div className="space-y-8">
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <span className="rounded-full border border-brand-100 bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700">
          Phase 2 Foundation Active
        </span>
        <h1 className="mt-3 text-2xl font-semibold tracking-tight text-slate-900">
          ClimaMed AI Workspace
        </h1>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-600">
          This workspace establishes the core full-stack application shell,
          typed API integration, and database connectivity verification. Domain
          models, datasets, forecasting pipelines, and inventory calculations are
          intentionally excluded from Phase 2 and will be built in upcoming
          phases.
        </p>
      </section>

      <BackendStatusCard health={health} />

      <section aria-labelledby="planned-workflow-heading" className="space-y-4">
        <div>
          <h2
            id="planned-workflow-heading"
            className="text-lg font-semibold text-slate-900"
          >
            Planned Decision-Support Workflow
          </h2>
          <p className="text-sm text-slate-600">
            Navigate to any module placeholder below to review its planned
            scope.
          </p>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          {WORKFLOW_STAGES.map((stage) => (
            <Link
              key={stage.path}
              to={stage.path}
              className="group rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-brand-600/40 hover:shadow"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-brand-50 text-xs font-bold text-brand-700">
                  {stage.step}
                </span>
                <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                  {stage.status}
                </span>
              </div>
              <h3 className="mt-3 text-base font-semibold text-slate-900 group-hover:text-brand-700">
                {stage.title}
              </h3>
              <p className="mt-1 text-sm text-slate-600">{stage.description}</p>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
