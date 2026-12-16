import { UpcomingModuleCard } from "../components/UpcomingModuleCard";

export function InventoryPage() {
  return (
    <UpcomingModuleCard
      title="Inventory Management"
      targetPhase="Upcoming Module"
      summary="Will monitor antimalarial stock levels, batch expiry timelines, and projected supply coverage to surface stock-out, excess-stock, and expiry risks."
      plannedScope={[
        "Track medicine products, batch lots, deliveries, and remaining shelf life.",
        "Evaluate First-Expired, First-Out (FEFO) dispatch and expiry exposure.",
        "Flag projected stock-out and overstock windows against forecasted demand.",
      ]}
      excludedNote="Inventory schemas, FEFO calculations, batch-expiry tracking, and stock-out risk logic are excluded from Phase 2 and reserved for Phase 3 and beyond."
    />
  );
}
