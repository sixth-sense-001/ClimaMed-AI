import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuthContext } from "../hooks/useAuthContext";
import { fetchDemoAccounts } from "../services/domainService";
import { ApiClientError } from "../services/apiClient";
import type { DemoAccount } from "../types/domain";
import { useEffect } from "react";

const DEMO_PASSWORD = "demo123";

export function LoginPage() {
  const auth = useAuthContext();
  const navigate = useNavigate();
  const [accounts, setAccounts] = useState<DemoAccount[]>([]);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetchDemoAccounts()
      .then(setAccounts)
      .catch(() => setAccounts([]));
  }, []);

  useEffect(() => {
    if (auth.isAuthenticated) navigate("/", { replace: true });
  }, [auth.isAuthenticated, navigate]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await auth.login(username.trim(), password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Login failed.",
      );
    } finally {
      setBusy(false);
    }
  };

  const quickLogin = async (name: string) => {
    setUsername(name);
    setPassword(DEMO_PASSWORD);
    setError(null);
    setBusy(true);
    try {
      await auth.login(name, DEMO_PASSWORD);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Login failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-md">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-brand-600 text-lg font-bold text-white">
            CM
          </div>
          <h1 className="text-2xl font-semibold text-slate-900">ClimaMed AI</h1>
          <p className="mt-1 text-sm text-slate-500">
            Climate-informed pharmaceutical demand &amp; inventory decision
            support — simulation prototype
          </p>
        </div>

        <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <span className="font-semibold">Demonstration Mode</span> — synthetic
          data and illustrative mathematical assumptions only. Not validated
          clinical or operational forecasts.
        </div>

        <form
          onSubmit={handleSubmit}
          className="mt-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <h2 className="text-base font-semibold text-slate-900">
            Sign in to the demo workspace
          </h2>
          <label className="mt-4 block text-sm">
            <span className="font-medium text-slate-700">Username</span>
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
              required
            />
          </label>
          <label className="mt-3 block text-sm">
            <span className="font-medium text-slate-700">Password</span>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
              required
            />
          </label>
          {error && (
            <p className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">
              {error}
            </p>
          )}
          <button
            type="submit"
            disabled={busy}
            className="mt-4 w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
          >
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>

        <div className="mt-4 rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Demo accounts (password: {DEMO_PASSWORD})
          </div>
          <div className="mt-2 space-y-2">
            {accounts.map((a) => (
              <button
                key={a.username}
                type="button"
                onClick={() => quickLogin(a.username)}
                disabled={busy}
                className="flex w-full items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-left text-sm hover:border-brand-600/40 hover:bg-brand-50 disabled:opacity-50"
              >
                <span>
                  <span className="font-medium text-slate-800">
                    {a.display_name}
                  </span>
                  <span className="ml-2 text-xs text-slate-500">
                    {a.role.split("_").join(" ")}
                  </span>
                </span>
                <span className="text-xs font-medium text-brand-700">
                  Sign in →
                </span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
