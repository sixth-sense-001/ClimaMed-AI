import { NavLink, Outlet } from "react-router-dom";
import { StatusPill } from "../components/StatusPill";
import { useAuthContext } from "../hooks/useAuthContext";
import type { UseHealthStatusResult } from "../hooks/useHealthStatus";
import type { NavItem } from "../types/navigation";

const NAV_ITEMS: NavItem[] = [
  {
    path: "/",
    label: "Dashboard",
    phaseLabel: "Phase 2",
    description: "System health and prototype overview",
  },
  {
    path: "/disease-forecast",
    label: "Disease Forecast",
    phaseLabel: "Upcoming",
    description: "Climate-informed malaria trend outlook",
  },
  {
    path: "/medicine-demand",
    label: "Medicine Demand",
    phaseLabel: "Upcoming",
    description: "Disease-informed vs. consumption demand",
  },
  {
    path: "/inventory",
    label: "Inventory Management",
    phaseLabel: "Upcoming",
    description: "Batch tracking, expiry & stock-out risk",
  },
  {
    path: "/recommendations",
    label: "Recommendations",
    phaseLabel: "Upcoming",
    description: "Explainable human-review advisories",
  },
];

interface AppLayoutProps {
  health: UseHealthStatusResult;
}

export function AppLayout({ health }: AppLayoutProps) {
  const auth = useAuthContext();

  const headerTone = health.isLoading
    ? "loading"
    : health.error
      ? "error"
      : health.data?.status === "ok" &&
          health.data.database.status === "connected"
        ? "ok"
        : "warning";

  const headerStatusText = health.isLoading
    ? "Checking API..."
    : health.error
      ? "API Offline"
      : health.data?.database.status === "connected"
        ? "API & DB Online"
        : "API Degraded";

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <div className="flex min-h-screen flex-col lg:flex-row">
        <aside className="w-full border-b border-slate-200 bg-white lg:w-72 lg:shrink-0 lg:border-b-0 lg:border-r">
          <div className="border-b border-slate-200 px-6 py-5">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-600 text-sm font-bold text-white">
                CM
              </div>
              <div>
                <div className="text-base font-semibold tracking-tight text-slate-900">
                  ClimaMed AI
                </div>
                <div className="text-xs text-slate-500">
                  Decision Support Prototype
                </div>
              </div>
            </div>
          </div>

          <nav aria-label="Primary navigation" className="p-4">
            <ul className="space-y-1.5">
              {NAV_ITEMS.map((item) => (
                <li key={item.path}>
                  <NavLink
                    to={item.path}
                    end={item.path === "/"}
                    className={({ isActive }) =>
                      `block rounded-lg px-3.5 py-2.5 transition ${
                        isActive
                          ? "bg-brand-50 text-brand-900 ring-1 ring-brand-600/20"
                          : "text-slate-700 hover:bg-slate-100"
                      }`
                    }
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-medium">{item.label}</span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
                          item.phaseLabel === "Phase 2"
                            ? "bg-brand-100 text-brand-700"
                            : "bg-slate-100 text-slate-500"
                        }`}
                      >
                        {item.phaseLabel}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {item.description}
                    </p>
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>

          <div className="border-t border-slate-200 px-6 py-4 text-xs text-slate-500">
            <div className="font-medium text-slate-700">Research Notice</div>
            <p className="mt-1 leading-relaxed">
              Research decision-support prototype only. Not a diagnostic tool,
              prescribing system, or automated ordering platform.
            </p>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="border-b border-slate-200 bg-white px-6 py-4">
            <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4">
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-brand-700">
                  Phase 2 — Core Project Scaffolding
                </p>
                <p className="text-sm text-slate-600">
                  Climate-informed pharmaceutical demand &amp; inventory support
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-600">
                  Auth: {auth.isAuthenticated ? "Signed in" : "Prototype mode"}
                </span>
                <StatusPill tone={headerTone} label={headerStatusText} />
              </div>
            </div>
          </header>

          <main className="flex-1 px-6 py-8">
            <div className="mx-auto max-w-6xl">
              <Outlet />
            </div>
          </main>
        </div>
      </div>
    </div>
  );
}
