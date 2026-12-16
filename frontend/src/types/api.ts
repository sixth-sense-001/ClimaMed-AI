export interface DatabaseHealth {
  status: "connected" | "disconnected";
  dialect: string;
  detail: string | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  auth_mode: string;
  database: DatabaseHealth;
  timestamp: string;
}

export interface ApiErrorPayload {
  error?: {
    code?: string;
    message?: string;
    path?: string;
  };
}
