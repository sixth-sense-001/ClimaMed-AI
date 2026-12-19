import { NavLink, Outlet } from "react-router-dom";
import { InsightAssistant } from "../components/InsightAssistant";
import { GuidedTour } from "../components/GuidedTour";
import { StatusPill } from "../components/StatusPill";
import { useGuidedTour } from "../context/TourContext";
import { useSimulation } from "../context/SimulationContext";
import { useAuthContext } from "../hooks/useAuthContext";
import { useTheme } from "../context/ThemeContext";
import type { UseHealthStatusResult } from "../hooks/useHealthStatus";
import type { NavItem } from "../types/navigation";

const NAV_ITEMS: NavItem[] = [
  {
    path: "/",
    label: "Dashboard",
    description: "KPIs, trends and inventory risk overview",
  },
  {
    path: "/disease-forecast",
    label: "Disease Forecast",
    description: "Climate-informed malaria case projections",
  },
  {
    path: "/medicine-demand",
    label: "Medicine Demand",
    description: "Disease-informed ACT demand estimates",
  },
  {
    path: "/inventory",
    label: "Inventory",
    description: "Batches, FEFO projection & stock-outs",
  },
  {
    path: "/recommendations",
    label: "Recommendations",
    description: "Explainable human-review advisories",
  },
  {
    path: "/reports",
    label: "Reports",
    description: "Forecast, demand, inventory & rec reports",
  },
  {
    path: "/simulation",
    label: "Simulation Control",
    description: "Scenario inputs & parameter overrides",
  },
];

interface AppLayoutProps {
  health: UseHealthStatusResult;
}

export function AppLayout({ health }: AppLayoutProps) {
  const auth = useAuthContext();
  const { theme, toggleTheme } = useTheme();
  const { startTour } = useGuidedTour();
  const { facilities, facilityId, setFacilityId, facility, facilitiesLoading } =
    useSimulation();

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
                  Climate & Pharmaceutical Supply Intelligence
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
              Decision-support prototype only. Not a diagnostic tool,
              prescribing system, or automated ordering platform.
            </p>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="border-b border-slate-200 bg-white px-6 py-4">
            <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4">
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-brand-700">
                  Climate-Informed Medicine Demand Forecasting
                </p>
                <p className="text-sm text-slate-600">
                  Pharmaceutical supply chain intelligence for facility planners
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <label className="flex items-center gap-2 text-xs text-slate-600">
                  Facility
                  <select
                    value={facilityId ?? ""}
                    onChange={(e) => setFacilityId(Number(e.target.value))}
                    disabled={facilitiesLoading || facilities.length === 0}
                    className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm text-slate-800"
                  >
                    {facilities.length === 0 && <option value="">None</option>}
                    {facilities.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.name} ({f.facility_code})
                      </option>
                    ))}
                  </select>
                </label>
                <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-600">
                  {auth.user ? `${auth.user.display_name} · ${auth.user.role.split("_").join(" ")}` : "Not signed in"}
                </span>
                {auth.user && (
                  <button
                    onClick={auth.logout}
                    className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
                  >
                    Sign out
                  </button>
                )}
                <button
                  onClick={startTour}
                  className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
                  aria-label="Restart guided tour"
                  title="Restart guided tour"
                >
                  ? Tour
                </button>
                <button
                  onClick={toggleTheme}
                  className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
                  aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
                  title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
                >
                  {theme === "dark" ? "☀ Light" : "☾ Dark"}
                </button>
                <StatusPill tone={headerTone} label={headerStatusText} />
              </div>
            </div>
            {facility && (
              <p className="mx-auto mt-1 max-w-6xl text-xs text-slate-400">
                {facility.facility_code} · {facility.district}, {facility.country}
              </p>
            )}
          </header>

          <main className="flex-1 px-6 py-8">
            <div className="mx-auto max-w-6xl">
              <Outlet />
            </div>
          </main>
        </div>
      </div>
      <InsightAssistant />
      <GuidedTour />
    </div>
  );
}
