import { UpcomingModuleCard } from "../components/UpcomingModuleCard";

export function RecommendationsPage() {
  return (
    <UpcomingModuleCard
      title="Recommendations"
      targetPhase="Upcoming Module"
      summary="Will present explainable, human-reviewable supply and replenishment advisories derived from disease-informed demand and inventory risk signals."
      plannedScope={[
        "Summarize recommended replenishment or redistribution actions with supporting evidence.",
        "Provide clear rationale linking climate/disease signals and batch risk.",
        "Support human-in-the-loop review status without automated ordering.",
      ]}
      excludedNote="Recommendation engines and advisory persistence are excluded from Phase 2. ClimaMed AI remains a decision-support prototype and does not automate procurement."
    />
  );
}
