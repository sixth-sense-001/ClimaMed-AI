import { CartesianGrid, LineChart, ResponsiveContainer, XAxis, YAxis } from "recharts";

interface ChartEmptyFrameProps {
  title: string;
  caption: string;
}

/**
 * Empty Recharts container prepared for future Phase 3+ time-series visualizations.
 * Intentionally renders no fabricated data points in Phase 2.
 */
export function ChartEmptyFrame({ title, caption }: ChartEmptyFrameProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
          No dataset connected
        </span>
      </div>
      <div className="relative mt-4 h-52 w-full rounded-lg border border-dashed border-slate-300 bg-slate-50/70">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={[]} margin={{ top: 16, right: 16, left: 0, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="period" tick={false} />
            <YAxis tick={false} />
          </LineChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center px-6 text-center">
          <p className="max-w-md rounded-md bg-white/90 px-4 py-2 text-xs text-slate-600 shadow-sm ring-1 ring-slate-200">
            {caption}
          </p>
        </div>
      </div>
    </div>
  );
}
