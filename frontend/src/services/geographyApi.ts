import { apiClient } from "./apiClient";
import type {
  DistrictItem,
  PaginatedResponse,
  PincodeLookup,
  StateItem,
} from "../types/geography";

export async function fetchStates(launchActiveOnly = false): Promise<PaginatedResponse<StateItem>> {
  const { data } = await apiClient.get<PaginatedResponse<StateItem>>("/geography/states", {
    params: { launch_active_only: launchActiveOnly, page: 1, page_size: 50 },
  });
  return data;
}

export async function fetchDistricts(stateId?: string): Promise<PaginatedResponse<DistrictItem>> {
  const { data } = await apiClient.get<PaginatedResponse<DistrictItem>>("/geography/districts", {
    params: { state_id: stateId || undefined, page: 1, page_size: 100 },
  });
  return data;
}

export async function lookupPincode(code: string): Promise<PincodeLookup> {
  const { data } = await apiClient.get<PincodeLookup>(`/geography/pincodes/${encodeURIComponent(code)}`);
  return data;
}
