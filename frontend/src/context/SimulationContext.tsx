import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { ApiClientError } from "../services/apiClient";
import { fetchFacilities } from "../services/domainService";
import { useAuthContext } from "../hooks/useAuthContext";
import {
  fetchLatestRun,
  fetchScenarios,
  resetDemoRun,
  runSimulation,
} from "../services/simulationService";
import type {
  Facility,
  SimulationParams,
  SimulationRun,
  SimulationScenario,
} from "../types/domain";

const FACILITY_KEY = "climamed.selectedFacilityId";

interface SimulationContextValue {
  facilities: Facility[];
  facilitiesLoading: boolean;
  facilityId: number | null;
  setFacilityId: (id: number) => void;
  facility: Facility | null;
  run: SimulationRun | null;
  runLoading: boolean;
  runError: string | null;
  scenarios: SimulationScenario[];
  /** Execute a fresh simulation run (optionally with param overrides). */
  executeRun: (opts?: {
    params_override?: Partial<SimulationParams>;
    scenario_id?: number | null;
    horizon_months?: number;
  }) => Promise<SimulationRun | null>;
  /** Reload the most recent persisted run without re-executing. */
  refreshLatest: () => Promise<void>;
  /** Reload the saved-scenario list (e.g., after creating one). */
  refreshScenarios: () => Promise<void>;
  /** Replace the in-memory run (e.g., after a recommendation status update). */
  setRun: (run: SimulationRun | null) => void;
  /** Restore the demo baseline for the selected facility. */
  resetDemo: () => Promise<SimulationRun | null>;
}

const SimulationContext = createContext<SimulationContextValue>({
  facilities: [],
  facilitiesLoading: true,
  facilityId: null,
  setFacilityId: () => {},
  facility: null,
  run: null,
  runLoading: false,
  runError: null,
  scenarios: [],
  executeRun: async () => null,
  refreshLatest: async () => {},
  refreshScenarios: async () => {},
  setRun: () => {},
  resetDemo: async () => null,
});

export function SimulationProvider({ children }: { children: ReactNode }) {
  const auth = useAuthContext();
  const assignedFacilityCode = auth.user?.facility_code ?? null;
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [facilitiesLoading, setFacilitiesLoading] = useState(true);
  const [facilityId, setFacilityIdState] = useState<number | null>(() => {
    const raw = window.localStorage.getItem(FACILITY_KEY);
    return raw ? Number(raw) : null;
  });
  const [run, setRun] = useState<SimulationRun | null>(null);
  const [runLoading, setRunLoading] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [scenarios, setScenarios] = useState<SimulationScenario[]>([]);

  const setFacilityId = useCallback((id: number) => {
    window.localStorage.setItem(FACILITY_KEY, String(id));
    setFacilityIdState(id);
    setRun(null);
    setRunError(null);
  }, []);

  // Load facilities + scenarios once.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [facRes, scenRes] = await Promise.all([
          fetchFacilities({ limit: 100 }),
          fetchScenarios().catch(() => null),
        ]);
        if (cancelled) return;
        const items = facRes.items.filter((f) => f.is_active);
        setFacilities(items);
        if (scenRes) setScenarios(scenRes.items);
        setFacilityIdState((prev) => {
          // Accounts scoped to a facility (e.g. the judge demo account) always
          // open their assigned facility; other users keep their stored choice.
          if (assignedFacilityCode) {
            const assigned = items.find(
              (f) => f.facility_code === assignedFacilityCode,
            );
            if (assigned) return assigned.id;
          }
          if (prev !== null && items.some((f) => f.id === prev)) return prev;
          return items[0]?.id ?? null;
        });
      } catch (err) {
        if (!cancelled) {
          setRunError(
            err instanceof ApiClientError ? err.message : "Failed to load facilities.",
          );
        }
      } finally {
        if (!cancelled) setFacilitiesLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [assignedFacilityCode]);

  const refreshLatest = useCallback(async () => {
    if (facilityId === null) return;
    setRunLoading(true);
    setRunError(null);
    try {
      const latest = await fetchLatestRun(facilityId);
      if (latest && "results" in latest) {
        setRun(latest as SimulationRun);
      } else {
        setRun(null);
      }
    } catch (err) {
      if (err instanceof ApiClientError && err.statusCode === 404) {
        setRun(null);
      } else {
        setRunError(
          err instanceof ApiClientError ? err.message : "Failed to load run.",
        );
      }
    } finally {
      setRunLoading(false);
    }
  }, [facilityId]);

  // Auto-load latest run when facility changes.
  useEffect(() => {
    void refreshLatest();
  }, [refreshLatest]);

  const executeRun = useCallback(
    async (opts?: {
      params_override?: Partial<SimulationParams>;
      scenario_id?: number | null;
      horizon_months?: number;
    }) => {
      if (facilityId === null) return null;
      setRunLoading(true);
      setRunError(null);
      try {
        const created = await runSimulation({
          facility_id: facilityId,
          scenario_id: opts?.scenario_id ?? null,
          horizon_months: opts?.horizon_months ?? 3,
          params_override: opts?.params_override,
        });
        setRun(created);
        return created;
      } catch (err) {
        setRunError(
          err instanceof ApiClientError ? err.message : "Simulation failed.",
        );
        return null;
      } finally {
        setRunLoading(false);
      }
    },
    [facilityId],
  );

  const refreshScenarios = useCallback(async () => {
    try {
      const res = await fetchScenarios();
      setScenarios(res.items);
    } catch {
      // Scenario list is auxiliary; keep the last known list on failure.
    }
  }, []);

  const resetDemo = useCallback(async () => {
    if (facilityId === null) return null;
    setRunLoading(true);
    setRunError(null);
    try {
      const fresh = await resetDemoRun(facilityId);
      setRun(fresh);
      fetchScenarios()
        .then((res) => setScenarios(res.items))
        .catch(() => {});
      return fresh;
    } catch (err) {
      setRunError(
        err instanceof ApiClientError ? err.message : "Reset failed.",
      );
      return null;
    } finally {
      setRunLoading(false);
    }
  }, [facilityId]);

  const facility = useMemo(
    () => facilities.find((f) => f.id === facilityId) ?? null,
    [facilities, facilityId],
  );

  const value = useMemo<SimulationContextValue>(
    () => ({
      facilities,
      facilitiesLoading,
      facilityId,
      setFacilityId,
      facility,
      run,
      runLoading,
      runError,
      scenarios,
      executeRun,
      refreshLatest,
      refreshScenarios,
      setRun,
      resetDemo,
    }),
    [
      facilities, facilitiesLoading, facilityId, setFacilityId, facility,
      run, runLoading, runError, scenarios, executeRun, refreshLatest,
      refreshScenarios, resetDemo,
    ],
  );

  return (
    <SimulationContext.Provider value={value}>
      {children}
    </SimulationContext.Provider>
  );
}

export function useSimulation(): SimulationContextValue {
  return useContext(SimulationContext);
}
