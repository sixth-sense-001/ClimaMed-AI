import type { ReactNode } from "react";

interface UpcomingModuleCardProps {
  title: string;
  targetPhase: string;
  summary: string;
  plannedScope: string[];
  excludedNote: string;
  children?: ReactNode;
}

export function UpcomingModuleCard({
  title,
  targetPhase,
  summary,
  plannedScope,
  excludedNote,
  children,
}: UpcomingModuleCardProps) {
  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center gap-3">
          <span className="rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
            Upcoming Module — {targetPhase}
          </span>
          <span className="rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
            Phase 2 Scaffolding Placeholder
          </span>
        </div>

        <h1 className="mt-4 text-2xl font-semibold tracking-tight text-slate-900">
          {title}
        </h1>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-600">
          {summary}
        </p>

        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-4">
            <h2 className="text-sm font-semibold text-slate-900">
              Planned Capabilities
            </h2>
            <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-slate-600">
              {plannedScope.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-amber-200 bg-amber-50/70 p-4">
            <h2 className="text-sm font-semibold text-amber-900">
              Phase 2 Scope Boundary
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-amber-900/90">
              {excludedNote}
            </p>
          </div>
        </div>
      </section>

      {children}
    </div>
  );
}
