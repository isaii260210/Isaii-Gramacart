import { apiClient } from "./apiClient";
import type {
  InboundShipmentDetail,
  InventoryBalanceRow,
  InventoryMovementRow,
  SellerInboundCreatePayload,
  SellerInventoryResponse,
  SellerWarehouseHub,
  WarehouseBinItem,
  WarehouseInventoryResponse,
  WarehouseReceiveItemPayload,
} from "../types/inventory";

export async function fetchSellerTargetWarehouses(): Promise<SellerWarehouseHub[]> {
  const { data } = await apiClient.get<SellerWarehouseHub[]>("/seller/warehouses");
  return data;
}

export async function fetchSellerInventory(): Promise<SellerInventoryResponse> {
  const { data } = await apiClient.get<SellerInventoryResponse>("/seller/inventory");
  return data;
}

export async function fetchSellerInbounds(): Promise<InboundShipmentDetail[]> {
  const { data } = await apiClient.get<InboundShipmentDetail[]>("/seller/inbound-shipments");
  return data;
}

export async function createSellerInbound(
  payload: SellerInboundCreatePayload
): Promise<InboundShipmentDetail> {
  const { data } = await apiClient.post<InboundShipmentDetail>("/seller/inbound-shipments", payload);
  return data;
}

export async function submitSellerInbound(inboundId: string): Promise<InboundShipmentDetail> {
  const { data } = await apiClient.post<InboundShipmentDetail>(
    `/seller/inbound-shipments/${inboundId}/submit`
  );
  return data;
}

export async function fetchWarehouseBins(
  warehouseId: string,
  params?: { zone_id?: string; is_pickable?: boolean }
): Promise<WarehouseBinItem[]> {
  const { data } = await apiClient.get<WarehouseBinItem[]>(`/warehouse/${warehouseId}/bins`, {
    params,
  });
  return data;
}

export async function createWarehouseBin(
  warehouseId: string,
  payload: { zone_id: string; bin_code: string; is_pickable: boolean; max_weight_kg?: number | null }
): Promise<WarehouseBinItem> {
  const { data } = await apiClient.post<WarehouseBinItem>(`/warehouse/${warehouseId}/bins`, payload);
  return data;
}

export async function fetchWarehouseInbounds(
  warehouseId: string,
  statusFilter?: string
): Promise<InboundShipmentDetail[]> {
  const { data } = await apiClient.get<InboundShipmentDetail[]>(
    `/warehouse/${warehouseId}/inbound-shipments`,
    { params: { status: statusFilter || undefined } }
  );
  return data;
}

export async function markWarehouseInboundArrived(
  warehouseId: string,
  inboundId: string
): Promise<InboundShipmentDetail> {
  const { data } = await apiClient.post<InboundShipmentDetail>(
    `/warehouse/${warehouseId}/inbound-shipments/${inboundId}/arrive`
  );
  return data;
}

export async function confirmWarehouseInboundReceipt(
  warehouseId: string,
  inboundId: string,
  payload: { notes?: string | null; items: WarehouseReceiveItemPayload[] }
): Promise<InboundShipmentDetail> {
  const { data } = await apiClient.post<InboundShipmentDetail>(
    `/warehouse/${warehouseId}/inbound-shipments/${inboundId}/receive`,
    payload
  );
  return data;
}

export async function fetchWarehouseInventory(
  warehouseId: string,
  params?: { q?: string; qc_status?: string; bin_id?: string }
): Promise<WarehouseInventoryResponse> {
  const { data } = await apiClient.get<WarehouseInventoryResponse>(
    `/warehouse/${warehouseId}/inventory`,
    {
      params: {
        q: params?.q || undefined,
        qc_status: params?.qc_status || undefined,
        bin_id: params?.bin_id || undefined,
      },
    }
  );
  return data;
}

export async function fetchWarehouseMovements(
  warehouseId: string,
  limit = 100
): Promise<InventoryMovementRow[]> {
  const { data } = await apiClient.get<InventoryMovementRow[]>(
    `/warehouse/${warehouseId}/inventory/movements`,
    { params: { limit } }
  );
  return data;
}

export async function adjustWarehouseInventory(
  warehouseId: string,
  payload: {
    inventory_balance_id: string;
    qty_delta: number;
    adjustment_type: "cycle_count_adjustment" | "damage_writeoff";
    reason: string;
  }
): Promise<InventoryBalanceRow> {
  const { data } = await apiClient.post<InventoryBalanceRow>(
    `/warehouse/${warehouseId}/inventory/adjust`,
    payload
  );
  return data;
}

export async function transferWarehouseInventory(
  warehouseId: string,
  payload: {
    source_balance_id: string;
    destination_bin_id: string;
    quantity: number;
    movement_kind: "putaway" | "bin_transfer";
    reason?: string | null;
  }
): Promise<InventoryBalanceRow> {
  const { data } = await apiClient.post<InventoryBalanceRow>(
    `/warehouse/${warehouseId}/inventory/transfer`,
    payload
  );
  return data;
}
