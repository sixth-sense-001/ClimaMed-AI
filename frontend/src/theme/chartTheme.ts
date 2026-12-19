import type { CSSProperties } from "react";
import { useTheme } from "../context/ThemeContext";

/**
 * Theme-aware colors for Recharts. Series colors (risk/status hues) are kept
 * identical in both themes so meaning is preserved; only chrome colors
 * (grid, ticks, tooltip surface) adapt.
 */
export interface ChartTheme {
  grid: string;
  tick: string;
  /** Card/surface color — used for area "lower bound" fills. */
  surface: string;
  tooltip: {
    contentStyle: CSSProperties;
    labelStyle: CSSProperties;
    itemStyle: CSSProperties;
  };
  legendColor: string;
}

export function useChartTheme(): ChartTheme {
  const { theme } = useTheme();
  const dark = theme === "dark";
  return {
    grid: dark ? "#334155" : "#e2e8f0",
    tick: dark ? "#94a3b8" : "#64748b",
    surface: dark ? "#0f172a" : "#ffffff",
    legendColor: dark ? "#cbd5e1" : "#334155",
    tooltip: {
      contentStyle: {
        backgroundColor: dark ? "#1e293b" : "#ffffff",
        border: `1px solid ${dark ? "#475569" : "#e2e8f0"}`,
        borderRadius: "8px",
        color: dark ? "#e2e8f0" : "#1e293b",
        fontSize: "12px",
      },
      labelStyle: { color: dark ? "#cbd5e1" : "#475569" },
      itemStyle: { color: dark ? "#e2e8f0" : "#1e293b" },
    },
  };
}
