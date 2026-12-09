import { apiClient } from "./apiClient";
import type {
  SellerOnboardingStatus,
  WarehouseSummary,
  WarehouseZoneItem,
} from "../types/portals";

export async function fetchSellerOnboardingStatus(): Promise<SellerOnboardingStatus> {
  const { data } = await apiClient.get<SellerOnboardingStatus>("/seller/onboarding/status");
  return data;
}

export async function fetchMyWarehouses(): Promise<WarehouseSummary[]> {
  const { data } = await apiClient.get<WarehouseSummary[]>("/warehouse/my-warehouses");
  return data;
}

export async function fetchWarehouseZones(warehouseId: string): Promise<WarehouseZoneItem[]> {
  const { data } = await apiClient.get<WarehouseZoneItem[]>(`/warehouse/${warehouseId}/zones`);
  return data;
}

export async function fetchAdminWarehouses(): Promise<WarehouseSummary[]> {
  const { data } = await apiClient.get<WarehouseSummary[]>("/admin/warehouses");
  return data;
}
