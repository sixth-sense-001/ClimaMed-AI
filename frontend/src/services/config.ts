const DEFAULT_API_BASE_URL = "http://localhost:8000";

function normalizeBaseUrl(url: string): string {
  return url.replace(/\/+$/, "");
}

export const apiConfig = {
  baseUrl: normalizeBaseUrl(
    import.meta.env.VITE_API_BASE_URL?.trim() || DEFAULT_API_BASE_URL,
  ),
  apiV1Prefix: "/api/v1",
  requestTimeoutMs: 5000,
} as const;

export function buildApiV1Url(path: string): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${apiConfig.baseUrl}${apiConfig.apiV1Prefix}${normalizedPath}`;
}
