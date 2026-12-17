import { apiRequest } from "./apiClient";
import type {
  AuthMe,
  DemoAccount,
  LoginResponse,
  Paginated,
} from "../types/domain";

export function fetchDemoAccounts(signal?: AbortSignal) {
  return apiRequest<DemoAccount[]>("/auth/demo-accounts", { signal });
}

export function demoLogin(username: string, password: string) {
  return apiRequest<LoginResponse>("/auth/login", {
    method: "POST",
    body: { username, password },
  });
}

export function fetchAuthMe(signal?: AbortSignal) {
  return apiRequest<AuthMe>("/auth/me", { signal });
}

export interface ListParams {
  limit?: number;
  offset?: number;
  facility_id?: number;
  [key: string]: string | number | boolean | undefined;
}

function qs(params?: ListParams): string {
  if (!params) return "";
  const entries = Object.entries(params).filter(
    ([, v]) => v !== undefined && v !== null && v !== "",
  );
  if (!entries.length) return "";
  return "?" + entries.map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join("&");
}

// --- Catalog ---

import type { Facility, FacilityMedicine, Medicine } from "../types/domain";

export function fetchFacilities(params?: ListParams) {
  return apiRequest<Paginated<Facility>>(`/facilities${qs(params)}`);
}

export function fetchMedicines(params?: ListParams) {
  return apiRequest<Paginated<Medicine>>(`/medicines${qs(params)}`);
}

export function fetchFacilityMedicines(params?: ListParams) {
  return apiRequest<Paginated<FacilityMedicine>>(`/facility-medicines${qs(params)}`);
}

// --- Inventory ---

import type {
  Delivery,
  InventoryBatch,
  StockMovement,
} from "../types/domain";

export function fetchBatches(params?: ListParams) {
  return apiRequest<Paginated<InventoryBatch>>(`/inventory-batches${qs(params)}`);
}

export function fetchMovements(params?: ListParams) {
  return apiRequest<Paginated<StockMovement>>(`/stock-movements${qs(params)}`);
}

export function fetchDeliveries(params?: ListParams) {
  return apiRequest<Paginated<Delivery>>(`/deliveries${qs(params)}`);
}

// --- Observations ---

import type {
  ClimateObservation,
  DiseaseObservation,
  DiseaseSummary,
} from "../types/domain";

export function fetchDiseaseObservations(params?: ListParams) {
  return apiRequest<Paginated<DiseaseObservation>>(`/disease-observations${qs(params)}`);
}

export function fetchClimateObservations(params?: ListParams) {
  return apiRequest<Paginated<ClimateObservation>>(`/climate-observations${qs(params)}`);
}

export function fetchDiseaseSummary() {
  return apiRequest<DiseaseSummary[]>("/diseases");
}
