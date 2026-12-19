import { apiRequest } from "./apiClient";

export interface InsightAskResponse {
  run_id: number;
  compare_run_id: number | null;
  /** "llm" = AI-generated; "rules" = deterministic explainer/fallback. */
  mode: "llm" | "rules";
  answer: string;
}

export function askInsight(
  payload: {
    run_id: number;
    question: string;
    compare_run_id?: number | null;
  },
  signal?: AbortSignal,
) {
  return apiRequest<InsightAskResponse>("/insights/ask", {
    method: "POST",
    body: payload,
    signal,
  });
}
