import { ChartEmptyFrame } from "../components/ChartEmptyFrame";
import { UpcomingModuleCard } from "../components/UpcomingModuleCard";

export function MedicineDemandPage() {
  return (
    <UpcomingModuleCard
      title="Medicine Demand"
      targetPhase="Upcoming Module"
      summary="Will translate predicted malaria caseloads into estimated antimalarial medicine demand and compare disease-informed estimates against conventional consumption-based forecasting."
      plannedScope={[
        "Map forecasted malaria cases to antimalarial product demand requirements.",
        "Compare consumption-only forecasts vs. climate/disease-informed forecasts.",
        "Highlight divergence windows ahead of seasonal surges.",
      ]}
      excludedNote="Medicine demand translation logic and product demand tables are scheduled for later phases. No fabricated consumption or forecast figures are shown."
    >
      <ChartEmptyFrame
        title="Demand Comparison Canvas"
        caption="Recharts visualization container initialized. Consumption-based vs. disease-informed demand comparisons will render here in a later phase."
      />
    </UpcomingModuleCard>
  );
}
