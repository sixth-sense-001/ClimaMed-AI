/** Domain types mirroring the backend Phase-3 + simulation API contracts. */

export interface Paginated<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface Facility {
  id: number;
  name: string;
  facility_code: string;
  district: string;
  province_or_region: string;
  country: string;
  facility_type: string;
  latitude: number | null;
  longitude: number | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Medicine {
  id: number;
  product_code: string;
  generic_name: string;
  formulation: string | null;
  strength: string | null;
  medicine_category: string;
  inventory_unit: string;
  description: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface FacilityMedicine {
  id: number;
  facility_id: number;
  medicine_id: number;
  lead_time_days: number | null;
  safety_stock_quantity: number | null;
  reorder_threshold: number | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface InventoryBatch {
  id: number;
  facility_medicine_id: number;
  batch_number: string;
  quantity_received: number;
  quantity_remaining: number;
  received_date: string;
  expiry_date: string;
  unit_cost: number | null;
  is_simulated: boolean;
  created_at: string;
  updated_at: string;
}

export interface StockMovement {
  id: number;
  inventory_batch_id: number;
  movement_type: string;
  quantity: number;
  reference: string | null;
  notes: string | null;
  occurred_at: string;
  is_simulated: boolean;
  created_at: string;
}

export interface DeliveryItem {
  id: number;
  delivery_id: number;
  facility_medicine_id: number;
  quantity_ordered: number;
  quantity_received: number;
  created_at: string;
  updated_at: string;
}

export interface Delivery {
  id: number;
  facility_id: number;
  delivery_reference: string | null;
  supplier_name: string | null;
  ordered_date: string | null;
  received_date: string | null;
  delivery_status: string;
  notes: string | null;
  is_simulated: boolean;
  created_at: string;
  updated_at: string;
  items: DeliveryItem[];
}

export interface DiseaseObservation {
  id: number;
  facility_id: number;
  disease_code: string;
  disease_name: string;
  period_start: string;
  period_end: string;
  reported_cases: number;
  data_source: string | null;
  is_simulated: boolean;
  created_at: string;
  updated_at: string;
}

export interface ClimateObservation {
  id: number;
  facility_id: number;
  observed_on: string;
  rainfall_mm: number | null;
  mean_temperature_c: number | null;
  relative_humidity_pct: number | null;
  data_source: string | null;
  is_simulated: boolean;
  created_at: string;
  updated_at: string;
}

export interface DiseaseSummary {
  disease_code: string;
  disease_name: string;
  observation_count: number;
}

// --- Simulation ---

export interface MedicineAssumption {
  treatment_eligibility: number;
  units_per_course: number;
  /** Fraction (0..1) of the eligible pool assigned to this product; null = auto. */
  allocation_share: number | null;
}

export interface IncomingDeliveryOverride {
  facility_medicine_id: number;
  quantity: number;
  month_offset: number;
}

export interface InventoryAdjustment {
  facility_medicine_id: number;
  delta_units: number;
}

export interface SimulationParams {
  rainfall_multiplier: number;
  temperature_anomaly_c: number;
  humidity_delta_pct: number;
  alpha_rainfall: number;
  beta_temperature: number;
  gamma_humidity: number;
  baseline_cases: number | null;
  compounding: boolean;
  treatment_eligibility: number;
  units_per_course: number;
  medicine_assumptions: Record<string, MedicineAssumption>;
  safety_stock_months: number;
  excess_coverage_months: number;
  expiry_warning_days: number;
  uncertainty_pct: number;
  incoming_deliveries: IncomingDeliveryOverride[];
  inventory_adjustments: InventoryAdjustment[];
}

export interface SimulationScenario {
  id: number;
  name: string;
  description: string | null;
  params: SimulationParams;
  is_default: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ClimateProjectionPoint {
  month: string;
  rainfall_mm: number;
  temperature_c: number;
  humidity_pct: number;
  rainfall_anomaly: number;
  temperature_anomaly: number;
  humidity_anomaly: number;
}

export interface DiseaseProjectionPoint {
  month: string;
  projected_cases: number;
  lower_bound: number;
  upper_bound: number;
  climate_factor: number;
  raw_factor?: number;
  factor_was_clamped?: boolean;
  climate_contributions?: {
    rainfall: number;
    temperature: number;
    humidity: number;
  };
  is_projection: boolean;
}

export interface DiseaseHistoryPoint {
  month: string;
  reported_cases: number;
}

export interface DemandMonth {
  month: string;
  projected_cases?: number;
  /** Cases allocated to this product: P * E * A_i (fractional). */
  eligible_cases?: number;
  /** Demand in the medicine's inventory_unit. */
  demand_units: number;
  total_units?: number;
}

export interface MedicineDemandSeries {
  facility_medicine_id: number;
  medicine_id: number;
  product_code: string;
  generic_name: string;
  inventory_unit: string;
  treatment_eligibility: number;
  units_per_course: number;
  /** Share of the eligible patient pool assigned to this product (0..1). */
  allocation_share: number;
  monthly_demand: DemandMonth[];
  total_demand_units: number;
}

export interface DemandTotalsPoint {
  month: string;
  projected_cases: number;
  total_units: number;
}

/**
 * One forecast month of FEFO inventory simulation.
 * Conservation: end_stock = opening_stock + incoming_units
 *              - expired_units - fulfilled_units
 * fulfilled_units + unmet_units = demand_units (unmet never deducted).
 */
export interface InventoryMonthPoint {
  month: string;
  opening_stock: number;
  incoming_units: number;
  expired_units: number;
  demand_units: number;
  fulfilled_units: number;
  unmet_units: number;
  end_stock: number;
}

export interface ExpiryEvent {
  month: string;
  batch_id: number | null;
  batch_number: string;
  expiry_date: string;
  quantity: number;
}

export interface FefoBatch {
  batch_id: number | null;
  batch_number: string;
  expiry_date: string;
  quantity_remaining: number;
  is_virtual: boolean;
}

export interface ExpiryAlert {
  batch_id: number | null;
  batch_number: string;
  expiry_date: string;
  quantity_at_risk: number;
}

export interface InventorySeries {
  facility_medicine_id: number;
  medicine_id: number;
  product_code: string;
  generic_name: string;
  inventory_unit: string;
  current_stock: number;
  safety_stock_target: number;
  avg_monthly_demand: number;
  final_projected_stock: number;
  fefo_order: FefoBatch[];
  monthly_projection: InventoryMonthPoint[];
  expiry_events: ExpiryEvent[];
  expiry_alerts: ExpiryAlert[];
  /** Ordered-but-not-received units; informational only, never counted as stock. */
  pending_on_order_units: number;
  expiry_convention: string;
  stockout_months: string[];
}

export interface Recommendation {
  id: string;
  /** STOCKOUT_WARNING | REPLENISH | LOW_SAFETY_STOCK | EXPIRY_RISK | EXCESS_STOCK */
  type: string;
  severity: "high" | "medium" | "low" | string;
  title: string;
  detail: string;
  calculation: string;
  suggested_quantity: number;
  facility_medicine_id: number;
  facility_name?: string | null;
  product_code?: string;
  medicine_name?: string | null;
  inventory_unit?: string;
  /** Machine-readable trigger, e.g. projected_stock_out, batch_expiry_risk. */
  trigger?: string;
  /** Forecast period the recommendation applies to. */
  forecast_period?: string;
  projected_impact?: string;
  suggested_action?: string;
  status: "pending_review" | "approved" | "rejected" | "deferred" | string;
}

export interface SimulationKpis {
  total_projected_cases: number;
  total_estimated_demand_units: number;
  current_total_stock_units: number;
  stockout_alerts: number;
  expiry_alerts: number;
  open_recommendations: number;
}

export interface SimulationResults {
  is_simulated: boolean;
  disclaimer: string;
  facility: { id: number; name: string; facility_code: string };
  horizon_months: number;
  projection_start_month: string;
  parameters: SimulationParams;
  derived_baselines: {
    baseline_cases: number;
    climate_baseline: Record<string, { mean: number; std: number }>;
    climate_observations_used: number;
    disease_observations_used: number;
  };
  formulas: { disease: string; demand: string; inventory: string };
  projection_notes?: string[];
  scenario?: { id: number; name: string; is_default: boolean };
  disease_history_monthly: DiseaseHistoryPoint[];
  climate_projection: ClimateProjectionPoint[];
  disease_projection: DiseaseProjectionPoint[];
  demand: {
    per_medicine: MedicineDemandSeries[];
    totals: DemandTotalsPoint[];
  };
  inventory: InventorySeries[];
  kpis: SimulationKpis;
  recommendations: Recommendation[];
}

export interface SimulationRun {
  id: number;
  scenario_id: number;
  facility_id: number;
  horizon_months: number;
  results: SimulationResults;
  created_at: string;
  updated_at: string;
}

export interface DemoAccount {
  username: string;
  role: string;
  display_name: string;
}

export interface AuthMe {
  authenticated: boolean;
  mode: string;
  user: {
    username: string;
    role: string;
    display_name: string;
  } | null;
  demo_accounts: DemoAccount[];
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  mode: string;
  user: {
    username: string;
    role: string;
    display_name: string;
    facility_code: string | null;
  };
}
