import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { registerTokenProvider } from "../services/apiClient";
import { demoLogin } from "../services/domainService";
import type { AuthState, DemoUser } from "../types/auth";

const TOKEN_KEY = "climamed.demo.token";
const USER_KEY = "climamed.demo.user";

function readStoredUser(): DemoUser | null {
  try {
    const raw = window.localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as DemoUser) : null;
  } catch {
    return null;
  }
}

const AuthContext = createContext<AuthState>({
  isAuthenticated: false,
  mode: "prototype_unauthenticated",
  user: null,
  login: async () => {},
  logout: () => {},
  getAccessToken: () => null,
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() =>
    window.localStorage.getItem(TOKEN_KEY),
  );
  const [user, setUser] = useState<DemoUser | null>(() => readStoredUser());

  const login = useCallback(async (username: string, password: string) => {
    const res = await demoLogin(username, password);
    window.localStorage.setItem(TOKEN_KEY, res.access_token);
    window.localStorage.setItem(USER_KEY, JSON.stringify(res.user));
    setToken(res.access_token);
    setUser(res.user);
  }, []);

  const logout = useCallback(() => {
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.removeItem(USER_KEY);
    setToken(null);
    setUser(null);
  }, []);

  const getAccessToken = useCallback(() => token, [token]);

  const value = useMemo<AuthState>(
    () => ({
      isAuthenticated: token !== null && user !== null,
      mode: token !== null ? "demo" : "prototype_unauthenticated",
      user,
      login,
      logout,
      getAccessToken,
    }),
    [token, user, login, logout, getAccessToken],
  );

  useEffect(() => {
    registerTokenProvider(getAccessToken);
  }, [getAccessToken]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuthContext(): AuthState {
  return useContext(AuthContext);
}
