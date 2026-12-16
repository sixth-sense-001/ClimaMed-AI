import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  type ReactNode,
} from "react";
import { registerTokenProvider } from "../services/apiClient";
import type { AuthState } from "../types/auth";

const defaultAuthState: AuthState = {
  isAuthenticated: false,
  mode: "prototype_unauthenticated",
  getAccessToken: () => null,
};

const AuthContext = createContext<AuthState>(defaultAuthState);

export function AuthProvider({ children }: { children: ReactNode }) {
  const value = useMemo<AuthState>(() => defaultAuthState, []);

  useEffect(() => {
    registerTokenProvider(value.getAccessToken);
  }, [value]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuthContext(): AuthState {
  return useContext(AuthContext);
}
