interface StatusPillProps {
  tone: "loading" | "ok" | "warning" | "error";
  label: string;
}

const TONE_CLASSES: Record<StatusPillProps["tone"], string> = {
  loading: "bg-slate-100 text-slate-700 border-slate-300",
  ok: "bg-emerald-50 text-emerald-800 border-emerald-200",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
  error: "bg-rose-50 text-rose-800 border-rose-200",
};

const DOT_CLASSES: Record<StatusPillProps["tone"], string> = {
  loading: "bg-slate-400 animate-pulse",
  ok: "bg-emerald-500",
  warning: "bg-amber-500",
  error: "bg-rose-500",
};

export function StatusPill({ tone, label }: StatusPillProps) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${TONE_CLASSES[tone]}`}
    >
      <span className={`h-2 w-2 rounded-full ${DOT_CLASSES[tone]}`} />
      {label}
    </span>
  );
}
