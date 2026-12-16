import { apiRequest } from "./apiClient";
import type { HealthResponse } from "../types/api";

export async function fetchHealthStatus(
  signal?: AbortSignal,
): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health", {
    method: "GET",
    signal,
    // Backend returns HTTP 503 with a structured HealthResponse when DB is disconnected.
    allowStatusCodes: [503],
  });
}
