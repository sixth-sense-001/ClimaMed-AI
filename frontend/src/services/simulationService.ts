import { apiRequest } from "./apiClient";
import type {
  SimulationParams,
  SimulationRun,
  SimulationScenario,
} from "../types/domain";
import type { Paginated } from "../types/domain";

export function fetchScenarios() {
  return apiRequest<Paginated<SimulationScenario>>("/simulation/scenarios?limit=100");
}

export function createScenario(payload: {
  name: string;
  description?: string;
  params: SimulationParams;
  is_default?: boolean;
}) {
  return apiRequest<SimulationScenario>("/simulation/scenarios", {
    method: "POST",
    body: payload,
  });
}

export function updateScenario(
  id: number,
  payload: Partial<{
    name: string;
    description: string | null;
    params: SimulationParams;
    is_default: boolean;
    is_active: boolean;
  }>,
) {
  return apiRequest<SimulationScenario>(`/simulation/scenarios/${id}`, {
    method: "PATCH",
    body: payload,
  });
}

export function deleteScenario(id: number) {
  return apiRequest<void>(`/simulation/scenarios/${id}`, { method: "DELETE" });
}

export interface RunSimulationPayload {
  facility_id: number;
  scenario_id?: number | null;
  horizon_months?: number;
  params_override?: Partial<SimulationParams>;
}

export function runSimulation(payload: RunSimulationPayload) {
  return apiRequest<SimulationRun>("/simulation/runs", {
    method: "POST",
    body: payload,
  });
}

export function fetchLatestRun(facilityId: number) {
  return apiRequest<SimulationRun>(
    `/simulation/runs/latest?facility_id=${facilityId}`,
    { allowStatusCodes: [404] },
  );
}

export function fetchRuns(facilityId?: number, limit = 20) {
  const q = facilityId ? `?facility_id=${facilityId}&limit=${limit}` : `?limit=${limit}`;
  return apiRequest<SimulationRun[]>(`/simulation/runs${q}`);
}

export function fetchRun(runId: number) {
  return apiRequest<SimulationRun>(`/simulation/runs/${runId}`);
}

/** Restore the demo baseline: clears regenerable runs for the facility and
 * executes a fresh default-scenario run. Seed data is never modified. */
export function resetDemoRun(facilityId: number, horizonMonths = 3) {
  return apiRequest<SimulationRun>(
    `/simulation/reset-demo?facility_id=${facilityId}&horizon_months=${horizonMonths}`,
    { method: "POST" },
  );
}

export function setRecommendationStatus(
  runId: number,
  recommendationId: string,
  status: "pending_review" | "approved" | "rejected" | "deferred",
) {
  return apiRequest<SimulationRun>(
    `/simulation/runs/${runId}/recommendations/${encodeURIComponent(recommendationId)}`,
    { method: "PATCH", body: { status } },
  );
}
