import { useCallback, useEffect, useState } from "react";
import { ApiClientError } from "../services/apiClient";
import { fetchHealthStatus } from "../services/healthService";
import type { HealthResponse } from "../types/api";

export interface UseHealthStatusResult {
  data: HealthResponse | null;
  isLoading: boolean;
  error: string | null;
  lastCheckedAt: string | null;
  refresh: () => void;
}

export function useHealthStatus(): UseHealthStatusResult {
  const [data, setData] = useState<HealthResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [lastCheckedAt, setLastCheckedAt] = useState<string | null>(null);
  const [refreshTick, setRefreshTick] = useState<number>(0);

  const refresh = useCallback(() => {
    setRefreshTick((prev) => prev + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setIsLoading(true);
    setError(null);

    fetchHealthStatus(controller.signal)
      .then((response) => {
        setData(response);
        setLastCheckedAt(new Date().toISOString());
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        setData(null);
        setLastCheckedAt(new Date().toISOString());
        if (err instanceof ApiClientError) {
          setError(err.message);
        } else if (err instanceof Error) {
          setError(err.message);
        } else {
          setError("Unknown error while checking backend health.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      });

    return () => {
      controller.abort();
    };
  }, [refreshTick]);

  return {
    data,
    isLoading,
    error,
    lastCheckedAt,
    refresh,
  };
}
