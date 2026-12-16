export type AuthMode = "prototype_unauthenticated" | "authenticated";

export interface AuthState {
  isAuthenticated: boolean;
  mode: AuthMode;
  /**
   * Placeholder hook for future token retrieval when authentication is
   * introduced in a subsequent phase. Returns null in Phase 2.
   */
  getAccessToken: () => string | null;
}
