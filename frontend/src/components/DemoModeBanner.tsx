export function DemoModeBanner() {
  return (
    <div className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
      <span className="font-semibold uppercase tracking-wide">
        Demonstration Mode
      </span>{" "}
      — Outputs are generated using synthetic data and illustrative mathematical
      assumptions. They are not validated clinical or operational forecasts.
    </div>
  );
}
