import type { ReactNode } from "react";
import { useSimulation } from "../context/SimulationContext";

interface SimulationGateProps {
  children: (run: NonNullable<ReturnType<typeof useSimulation>["run"]>) => ReactNode;
}

/**
 * Renders children only when a simulation run is available; otherwise shows a
 * prompt to run the baseline simulation for the selected facility.
 */
export function SimulationGate({ children }: SimulationGateProps) {
  const { run, runLoading, runError, facilityId, executeRun } = useSimulation();

  if (runLoading && !run) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
        Loading latest simulation run…
      </div>
    );
  }

  if (run) {
    return <>{children(run)}</>;
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-10 text-center">
      <h2 className="text-lg font-semibold text-slate-900">
        No simulation run yet
      </h2>
      <p className="mx-auto mt-2 max-w-md text-sm text-slate-600">
        Run the baseline simulation for the selected facility to populate this
        module. All outputs are simulated.
      </p>
      {runError && (
        <p className="mt-3 text-sm text-rose-600">{runError}</p>
      )}
      <button
        onClick={() => void executeRun({ horizon_months: 3 })}
        disabled={runLoading || facilityId === null}
        className="mt-4 rounded-lg bg-brand-600 px-5 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
      >
        {runLoading ? "Running…" : "Run baseline simulation"}
      </button>
    </div>
  );
}
