import { buildApiV1Url, apiConfig } from "./config";
import type { ApiErrorPayload } from "../types/api";

export class ApiClientError extends Error {
  public readonly statusCode: number | null;
  public readonly isNetworkError: boolean;

  constructor(
    message: string,
    options: { statusCode?: number | null; isNetworkError?: boolean } = {},
  ) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = options.statusCode ?? null;
    this.isNetworkError = options.isNetworkError ?? false;
  }
}

export type TokenProvider = () => string | null;

let tokenProvider: TokenProvider = () => null;

/**
 * Registers an optional token provider for future authenticated requests
 * without rewriting service callers.
 */
export function registerTokenProvider(provider: TokenProvider): void {
  tokenProvider = provider;
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  signal?: AbortSignal;
  /** JSON-serializable request body (sets Content-Type: application/json). */
  body?: unknown;
  /**
   * Allows callers (e.g., health checks) to inspect structured JSON payloads
   * returned with non-2xx status codes such as HTTP 503.
   */
  allowStatusCodes?: number[];
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => {
    controller.abort();
  }, apiConfig.requestTimeoutMs);

  const forwardAbort = () => controller.abort();
  options.signal?.addEventListener("abort", forwardAbort);

  const headers: Record<string, string> = {
    Accept: "application/json",
  };

  let body: string | undefined;
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }

  const token = tokenProvider();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  try {
    const response = await fetch(buildApiV1Url(path), {
      method: options.method ?? "GET",
      headers,
      body,
      signal: controller.signal,
    });

    const isAllowedStatus =
      response.ok || (options.allowStatusCodes?.includes(response.status) ?? false);

    if (!isAllowedStatus) {
      let message = `Backend returned HTTP ${response.status}.`;
      try {
        const errorBody = (await response.json()) as ApiErrorPayload;
        if (errorBody.error?.message) {
          message = errorBody.error.message;
        }
      } catch {
        // Ignore JSON parse errors on unexpected non-JSON error responses.
      }
      throw new ApiClientError(message, { statusCode: response.status });
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }

    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiClientError(
        "Request to backend timed out or was cancelled.",
        { isNetworkError: true },
      );
    }

    throw new ApiClientError(
      "Unable to reach the ClimaMed AI backend service. Verify the API server is running and CORS is configured.",
      { isNetworkError: true },
    );
  } finally {
    window.clearTimeout(timeoutId);
    options.signal?.removeEventListener("abort", forwardAbort);
  }
}
