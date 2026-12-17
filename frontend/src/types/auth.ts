export type AuthMode =
  | "prototype_unauthenticated"
  | "demo"
  | "authenticated";

export interface DemoUser {
  username: string;
  role: string;
  display_name: string;
  facility_code?: string | null;
}

export interface AuthState {
  isAuthenticated: boolean;
  mode: AuthMode;
  user: DemoUser | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  getAccessToken: () => string | null;
}
