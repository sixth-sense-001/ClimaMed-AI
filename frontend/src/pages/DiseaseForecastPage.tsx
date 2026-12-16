import { ChartEmptyFrame } from "../components/ChartEmptyFrame";
import { UpcomingModuleCard } from "../components/UpcomingModuleCard";

export function DiseaseForecastPage() {
  return (
    <UpcomingModuleCard
      title="Disease Forecast"
      targetPhase="Upcoming Module"
      summary="Will combine historical malaria case observations with climate covariates (such as rainfall, temperature, and humidity) to project near-term malaria incidence trends."
      plannedScope={[
        "Ingest and validate historical malaria and climate observation series.",
        "Visualize baseline vs. climate-informed malaria case projections.",
        "Expose forecast uncertainty intervals and model assumptions for review.",
      ]}
      excludedNote="No malaria datasets, climate ingestion pipelines, or forecasting models are implemented in Phase 2. No synthetic or placeholder metrics are displayed."
    >
      <ChartEmptyFrame
        title="Malaria Trend Forecast Canvas"
        caption="Recharts visualization container initialized. Time-series projections will render here once Phase 3+ datasets and forecasting endpoints are implemented."
      />
    </UpcomingModuleCard>
  );
}
