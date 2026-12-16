import { apiConfig } from "../services/config";
import type { UseHealthStatusResult } from "../hooks/useHealthStatus";
import { StatusPill } from "./StatusPill";

interface BackendStatusCardProps {
  health: UseHealthStatusResult;
}

export function BackendStatusCard({ health }: BackendStatusCardProps) {
  const { data, isLoading, error, lastCheckedAt, refresh } = health;

  const backendTone = isLoading
    ? "loading"
    : error
      ? "error"
      : data?.status === "ok"
        ? "ok"
        : "warning";

  const backendLabel = isLoading
    ? "Checking backend..."
    : error
      ? "Backend unavailable"
      : data?.status === "ok"
        ? "Backend online"
        : "Backend degraded";

  const dbTone = isLoading
    ? "loading"
    : !data
      ? "error"
      : data.database.status === "connected"
        ? "ok"
        : "error";

  const dbLabel = isLoading
    ? "Checking database..."
    : !data
      ? "Unknown (backend unreachable)"
      : data.database.status === "connected"
        ? `Connected (${data.database.dialect})`
        : `Disconnected (${data.database.dialect})`;

  return (
    <section
      aria-labelledby="system-connectivity-heading"
      className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2
            id="system-connectivity-heading"
            className="text-base font-semibold text-slate-900"
          >
            System &amp; Database Connectivity
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Live check against{" "}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-800">
              {apiConfig.baseUrl}/api/v1/health
            </code>
          </p>
        </div>

        <button
          type="button"
          onClick={refresh}
          disabled={isLoading}
          className="inline-flex items-center rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isLoading ? "Checking..." : "Retry Check"}
        </button>
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-slate-500">
            Backend API Status
          </div>
          <div className="mt-2">
            <StatusPill tone={backendTone} label={backendLabel} />
          </div>
          {data && (
            <dl className="mt-3 space-y-1 text-xs text-slate-600">
              <div className="flex justify-between gap-2">
                <dt>Service:</dt>
                <dd className="font-medium text-slate-800">{data.service}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt>Environment:</dt>
                <dd className="font-medium text-slate-800">{data.environment}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt>Auth mode:</dt>
                <dd className="font-medium text-slate-800">{data.auth_mode}</dd>
              </div>
            </dl>
          )}
        </div>

        <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-slate-500">
            Database Connectivity
          </div>
          <div className="mt-2">
            <StatusPill tone={dbTone} label={dbLabel} />
          </div>
          {data?.database.detail && (
            <p className="mt-3 text-xs text-rose-700">{data.database.detail}</p>
          )}
          {!data && !isLoading && (
            <p className="mt-3 text-xs text-slate-600">
              Database status cannot be verified until the backend API responds.
            </p>
          )}
          {data && data.database.status === "connected" && (
            <p className="mt-3 text-xs text-slate-600">
              SQLAlchemy session probe succeeded. Domain schema tables are
              reserved for Phase 3.
            </p>
          )}
        </div>
      </div>

      {isLoading && (
        <div
          role="status"
          className="mt-4 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700"
        >
          Connecting to backend health endpoint...
        </div>
      )}

      {error && !isLoading && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          <p className="font-medium">Backend connection error</p>
          <p className="mt-1 text-rose-700">{error}</p>
        </div>
      )}

      {lastCheckedAt && (
        <p className="mt-4 text-xs text-slate-500">
          Last checked: {new Date(lastCheckedAt).toLocaleString()}
        </p>
      )}
    </section>
  );
}
