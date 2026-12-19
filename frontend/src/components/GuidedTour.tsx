import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useGuidedTour } from "../context/TourContext";

const SEEN_KEY = "climamed.tour.seen.v1";

type Phase = "hidden" | "welcome" | "steps";

interface TourStep {
  /** Route to navigate to before showing the step (null = stay). */
  path: string | null;
  /** data-tour anchor to spotlight; null = centered card. */
  anchor: string | null;
  title: string;
  body: string;
}

const STEPS: TourStep[] = [
  {
    path: "/",
    anchor: "dashboard-chart",
    title: "Dashboard & simulation overview",
    body: "This dashboard summarises the latest persisted simulation run for the selected facility: projected malaria cases, medicine demand and inventory risk. The chart compares observed (simulated) history with the model's projection — the dashed line is simulated output, not a validated forecast.",
  },
  {
    path: "/disease-forecast",
    anchor: "forecast-chart",
    title: "Climate-informed disease forecast",
    body: "Rainfall, temperature and humidity anomalies feed the transparent illustrative formula P_next = P_prev × (1 + αR + βT + γH). Climate drivers are scenario inputs — the projection is a planning aid, and the shaded band is an illustrative range rather than a statistical confidence interval.",
  },
  {
    path: "/medicine-demand",
    anchor: "demand-table",
    title: "Medicine demand calculation",
    body: "Demand per product is D = P × E × A × U — projected cases × treatment eligibility × allocation share × units per course. Allocation shares partition the eligible patient pool so alternative medicines never double-count the same cases. Eligibility and units-per-course are illustrative assumptions, not clinical dosing guidance.",
  },
  {
    path: "/inventory",
    anchor: "inventory-card",
    title: "Inventory, stock-out & expiry risk",
    body: "Stock is projected month-by-month using FEFO (first-expiry-first-out) batch consumption. Watch for stock-out months, projected write-offs and safety-stock breaches. Pending deliveries are shown but deliberately not counted as available stock.",
  },
  {
    path: "/recommendations",
    anchor: "recommendations-list",
    title: "Explainable recommendations",
    body: "Each risk signal becomes a traceable advisory showing its trigger, forecast period, calculation and suggested quantity. Nothing is ordered automatically — a human reviewer approves, rejects or defers every item, and decisions are recorded on the run.",
  },
  {
    path: null,
    anchor: "assistant-button",
    title: "Insight Assistant",
    body: "The assistant (bottom-right) explains the currently selected persisted run — its forecast, shortage risks, recommendations and comparisons — using only stored run values. It cannot modify data, run hidden simulations, or place orders.",
  },
  {
    path: null,
    anchor: null,
    title: "You're ready to explore",
    body: "Use Simulation Control to try prepared scenarios or adjust parameters, Reports to compare runs, and the header toggle for dark mode. You can restart this tour anytime via the ? button. Remember: all data is synthetic and all outputs are illustrative.",
  },
];

const PAD = 8;
const TIP_W = 340;

function hasSeen(): boolean {
  try {
    return window.localStorage.getItem(SEEN_KEY) === "1";
  } catch {
    return true; // storage unavailable — don't nag
  }
}

function markSeen() {
  try {
    window.localStorage.setItem(SEEN_KEY, "1");
  } catch {
    /* ignore */
  }
}

export function GuidedTour() {
  const { tourNonce } = useGuidedTour();
  const navigate = useNavigate();
  const location = useLocation();
  const [phase, setPhase] = useState<Phase>(() =>
    hasSeen() ? "hidden" : "welcome",
  );
  const [stepIdx, setStepIdx] = useState(0);
  const [rect, setRect] = useState<DOMRect | null>(null);
  const pollRef = useRef<number | null>(null);

  const step = phase === "steps" ? STEPS[stepIdx] : null;

  const close = useCallback(() => {
    markSeen();
    setPhase("hidden");
    setStepIdx(0);
    setRect(null);
  }, []);

  // External restart request (header "?" button).
  useEffect(() => {
    if (tourNonce > 0) {
      setStepIdx(0);
      setPhase("steps");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tourNonce]);

  // Navigate + locate the anchor for the current step.
  useEffect(() => {
    if (phase !== "steps" || !step) return;
    if (step.path && location.pathname !== step.path) {
      navigate(step.path);
    }
    let attempts = 0;
    const find = () => {
      attempts += 1;
      if (!step.anchor) {
        setRect(null);
        return;
      }
      const el = document.querySelector(`[data-tour="${step.anchor}"]`);
      if (el) {
        const r = el.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) {
          setRect(r);
          return;
        }
      }
      if (attempts < 20) {
        pollRef.current = window.setTimeout(find, 120);
      } else {
        setRect(null); // anchor missing — show centered fallback
      }
    };
    find();
    return () => {
      if (pollRef.current !== null) window.clearTimeout(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, stepIdx]);

  // Keep the spotlight glued to the element while scrolling/resizing.
  useEffect(() => {
    if (phase !== "steps" || !step?.anchor) return;
    const update = () => {
      const el = document.querySelector(`[data-tour="${step.anchor}"]`);
      if (el) {
        const r = el.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) setRect(r);
      }
    };
    window.addEventListener("resize", update);
    window.addEventListener("scroll", update, true);
    return () => {
      window.removeEventListener("resize", update);
      window.removeEventListener("scroll", update, true);
    };
  }, [phase, step?.anchor]);

  if (phase === "hidden") return null;

  const isLast = stepIdx === STEPS.length - 1;
  const isFirst = stepIdx === 0;

  const goNext = () => {
    if (isLast) {
      close();
    } else {
      setStepIdx((i) => i + 1);
      setRect(null);
    }
  };
  const goPrev = () => {
    if (!isFirst) {
      setStepIdx((i) => i - 1);
      setRect(null);
    }
  };

  // Tooltip placement relative to the spotlight rect.
  let tipStyle: React.CSSProperties;
  if (rect) {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const left = Math.min(
      Math.max(PAD, rect.left + rect.width / 2 - TIP_W / 2),
      Math.max(PAD, vw - TIP_W - PAD),
    );
    const below = rect.bottom + 240 < vh;
    const top = below
      ? rect.bottom + 12
      : Math.max(PAD, rect.top - 250);
    tipStyle = { position: "fixed", left, top, width: TIP_W, maxWidth: "calc(100vw - 16px)" };
  } else {
    tipStyle = {
      position: "fixed",
      left: "50%",
      top: "50%",
      transform: "translate(-50%, -50%)",
      width: TIP_W,
      maxWidth: "calc(100vw - 16px)",
    };
  }

  const card = (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-2xl">
      {phase === "welcome" ? (
        <>
          <h2 className="text-lg font-semibold text-slate-900">
            Welcome to ClimaMed AI
          </h2>
          <p className="mt-2 text-sm text-slate-600">
            Explore how climate-informed disease projections can support
            medicine demand planning, inventory risk assessment, and
            explainable replenishment decisions.
          </p>
          <p className="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
            This demonstration uses synthetic data and illustrative forecasting
            assumptions — outputs are not validated clinical or operational
            forecasts.
          </p>
          <div className="mt-4 flex flex-col gap-2 sm:flex-row">
            <button
              type="button"
              onClick={() => {
                markSeen();
                setStepIdx(0);
                setPhase("steps");
              }}
              className="flex-1 rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700"
            >
              Start Guided Demo
            </button>
            <button
              type="button"
              onClick={close}
              className="flex-1 rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-medium text-slate-600 hover:bg-slate-50"
            >
              Explore Freely
            </button>
          </div>
        </>
      ) : step ? (
        <>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-brand-700">
              Step {stepIdx + 1} of {STEPS.length}
            </span>
            <button
              type="button"
              onClick={close}
              className="text-xs text-slate-400 hover:text-slate-600"
            >
              Skip tour
            </button>
          </div>
          <h2 className="mt-1 text-base font-semibold text-slate-900">
            {step.title}
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-slate-600">
            {step.body}
          </p>
          <div className="mt-4 flex items-center justify-between">
            <button
              type="button"
              onClick={goPrev}
              disabled={isFirst}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-40"
            >
              ← Previous
            </button>
            <div className="flex gap-1">
              {STEPS.map((_, i) => (
                <span
                  key={i}
                  className={`h-1.5 w-1.5 rounded-full ${
                    i === stepIdx ? "bg-brand-600" : "bg-slate-300"
                  }`}
                />
              ))}
            </div>
            <button
              type="button"
              onClick={goNext}
              className="rounded-lg bg-brand-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-brand-700"
            >
              {isLast ? "Finish" : "Next →"}
            </button>
          </div>
        </>
      ) : null}
    </div>
  );

  return (
    <div className="fixed inset-0 z-[70]" role="dialog" aria-modal="true" aria-label="Guided demo tour">
      {phase === "steps" && rect && (
        <div
          aria-hidden
          className="pointer-events-none absolute rounded-xl ring-2 ring-brand-500 transition-all duration-200"
          style={{
            left: rect.left - PAD,
            top: rect.top - PAD,
            width: rect.width + PAD * 2,
            height: rect.height + PAD * 2,
            boxShadow: "0 0 0 9999px rgba(15, 23, 42, 0.55)",
          }}
        />
      )}
      {phase === "steps" && !rect && (
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0"
          style={{ backgroundColor: "rgba(15, 23, 42, 0.45)" }}
        />
      )}
      {phase === "welcome" && (
        <div className="absolute inset-0 bg-slate-900/50" aria-hidden />
      )}
      <div style={tipStyle} className="z-10">
        {card}
      </div>
    </div>
  );
}
