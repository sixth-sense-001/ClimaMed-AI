import { useCallback, useEffect, useRef, useState } from "react";
import { askInsight } from "../services/insightService";
import { fetchRuns } from "../services/simulationService";
import { useSimulation } from "../context/SimulationContext";
import type { SimulationRun } from "../types/domain";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  mode?: "llm" | "rules";
}

const SUGGESTED_QUESTIONS = [
  "Explain this forecast",
  "Why did medicine demand change?",
  "Which medicine faces the highest shortage risk?",
  "Explain the replenishment recommendation",
  "What could cause this expiry risk?",
  "Compare this run with the baseline",
  "What assumptions should I be aware of?",
];

const COMPARE_QUESTION = "Compare this run with the baseline";

/** Honest status lines — the answer itself comes from the deterministic
 * rule-based explainer or the configured LLM; this is presentation only. */
const STATUS_LINES = [
  "Reviewing selected simulation…",
  "Checking forecast and inventory indicators…",
  "Preparing explanation…",
];

const MIN_THINKING_MS = 800;

function sleep(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

function pickBaselineRun(
  runs: SimulationRun[],
  currentId: number,
): number | null {
  const others = runs.filter((r) => r.id !== currentId);
  if (others.length === 0) return null;
  const def = others.find((r) => r.results.scenario?.is_default);
  return (def ?? others[0]).id;
}

export function InsightAssistant() {
  const { run, facility, facilityId, runLoading } = useSimulation();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [statusIdx, setStatusIdx] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const sendingRef = useRef(false);
  const requestSeq = useRef(0);
  const runIdRef = useRef<number | null>(null);
  const mountedRef = useRef(true);

  // Chat history is session-scoped: reset whenever the selected run changes
  // so answers can never be mistaken as belonging to a different run.
  const runId = run?.id ?? null;
  runIdRef.current = runId;
  useEffect(() => {
    setMessages([]);
    setError(null);
    // Invalidate any in-flight answer for the previous run.
    requestSeq.current += 1;
    abortRef.current?.abort();
    abortRef.current = null;
    sendingRef.current = false;
    setSending(false);
  }, [runId]);

  // Abort in-flight requests on unmount.
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      abortRef.current?.abort();
    };
  }, []);

  // Rotate the thinking status text while a request is in flight.
  useEffect(() => {
    if (!sending) {
      setStatusIdx(0);
      return;
    }
    const id = window.setInterval(
      () => setStatusIdx((i) => (i + 1) % STATUS_LINES.length),
      1100,
    );
    return () => window.clearInterval(id);
  }, [sending]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [messages, sending, statusIdx]);

  const send = useCallback(
    async (question: string) => {
      const q = question.trim();
      if (!q || sendingRef.current || run === null) return;
      const runIdAtSend = run.id;
      const seq = ++requestSeq.current;
      sendingRef.current = true;
      setSending(true);
      setStatusIdx(0);
      setError(null);
      setInput("");
      setMessages((m) => [...m, { role: "user", content: q }]);
      const controller = new AbortController();
      abortRef.current?.abort();
      abortRef.current = controller;
      const started = Date.now();
      try {
        let compareRunId: number | null = null;
        if (q === COMPARE_QUESTION && facilityId !== null) {
          const runs = await fetchRuns(facilityId, 20).catch(() => [] as SimulationRun[]);
          compareRunId = pickBaselineRun(runs, run.id);
        }
        const res = await askInsight(
          {
            run_id: run.id,
            question: q,
            compare_run_id: compareRunId,
          },
          controller.signal,
        );
        // Bounded presentation delay so the thinking state is visible even
        // for fast rule-based answers. Errors skip this delay entirely.
        const remaining = MIN_THINKING_MS - (Date.now() - started);
        if (remaining > 0) await sleep(remaining);
        // Stale-response guard: drop the answer if the run changed or a newer
        // request superseded this one while we were waiting.
        if (
          !mountedRef.current ||
          requestSeq.current !== seq ||
          runIdRef.current !== runIdAtSend
        ) {
          return;
        }
        setMessages((m) => [
          ...m,
          { role: "assistant", content: res.answer, mode: res.mode },
        ]);
      } catch {
        if (
          !mountedRef.current ||
          requestSeq.current !== seq ||
          runIdRef.current !== runIdAtSend
        ) {
          return;
        }
        setError(
          "The assistant could not answer right now. The dashboard data is unaffected — try again.",
        );
      } finally {
        if (requestSeq.current === seq) {
          sendingRef.current = false;
          if (mountedRef.current) setSending(false);
        }
      }
    },
    [run, facilityId],
  );

  const runLabel = run
    ? `Run #${run.id} · ${run.results.scenario?.name ?? "default scenario"} · ${facility?.name ?? "facility"}`
    : "No simulation run selected";

  return (
    <>
      {!open && (
        <button
          data-tour="assistant-button"
          onClick={() => setOpen(true)}
          className="fixed bottom-4 right-4 z-40 flex items-center gap-2 rounded-full bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-lg hover:bg-brand-700"
          aria-label="Open Insight Assistant"
        >
          <span aria-hidden>✦</span> Insight Assistant
        </button>
      )}

      {open && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-slate-900/30 sm:bg-transparent"
          role="dialog"
          aria-label="Insight Assistant"
        >
          <div className="flex h-full w-full flex-col bg-white shadow-2xl sm:w-[26rem] sm:border-l sm:border-slate-200">
            {/* Header */}
            <div className="border-b border-slate-200 px-4 py-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-semibold text-slate-900">
                    Insight Assistant
                  </div>
                  <div className="mt-0.5 truncate text-xs text-slate-500" title={runLabel}>
                    {runLoading ? "Loading run…" : runLabel}
                  </div>
                </div>
                <button
                  onClick={() => setOpen(false)}
                  className="rounded-md px-2 py-1 text-sm text-slate-500 hover:bg-slate-100"
                  aria-label="Close Insight Assistant"
                >
                  ✕
                </button>
              </div>
              <p className="mt-2 text-[11px] leading-snug text-slate-400">
                Explains the selected simulation run only. All figures are
                simulated data — decision support, not clinical advice.
              </p>
            </div>

            {/* Messages */}
            <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto px-4 py-3">
              {messages.length === 0 && (
                <div className="rounded-lg border border-dashed border-slate-200 p-4 text-center">
                  <p className="text-sm text-slate-600">
                    Ask about the forecast, climate drivers, medicine demand,
                    stock-outs, expiry risk, or recommendations for this run.
                  </p>
                  <p className="mt-2 text-[11px] text-slate-400">
                    Answers use only the stored results of the selected run.
                  </p>
                </div>
              )}
              {messages.map((m, i) => (
                <div
                  key={i}
                  className={
                    m.role === "user"
                      ? "ml-8 rounded-lg bg-brand-600 px-3 py-2 text-sm text-white"
                      : "mr-4 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800"
                  }
                >
                  <div className="whitespace-pre-wrap leading-relaxed">
                    {m.content}
                  </div>
                  {m.mode === "rules" && (
                    <div className="mt-1.5 text-[10px] uppercase tracking-wide text-slate-400">
                      rule-based explainer
                    </div>
                  )}
                </div>
              ))}
              {sending && (
                <div className="mr-4 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-500">
                  <span className="mr-2 inline-block h-2 w-2 animate-pulse rounded-full bg-brand-600 align-middle" />
                  {STATUS_LINES[statusIdx]}
                </div>
              )}
            </div>

            {/* Suggested questions */}
            <div className="border-t border-slate-100 px-4 pt-2">
              <div className="flex flex-wrap gap-1.5">
                {SUGGESTED_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    onClick={() => void send(q)}
                    disabled={sending || run === null}
                    className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] text-slate-600 hover:border-brand-300 hover:text-brand-700 disabled:opacity-50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>

            {/* Error + input */}
            <div className="border-t border-slate-200 p-3">
              {error && (
                <p className="mb-2 rounded-md bg-rose-50 px-2 py-1.5 text-xs text-rose-700">
                  {error}
                </p>
              )}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void send(input);
                }}
                className="flex gap-2"
              >
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder={
                    run === null
                      ? "Run a simulation first…"
                      : "Ask about this simulation…"
                  }
                  disabled={sending || run === null}
                  className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none disabled:bg-slate-50"
                />
                <button
                  type="submit"
                  disabled={sending || run === null || !input.trim()}
                  className="rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
                >
                  Send
                </button>
              </form>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
