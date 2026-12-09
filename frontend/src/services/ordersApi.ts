import { apiClient } from "./apiClient";
import type { PaginatedResponse } from "../types/geography";
import type {
  CheckoutResult,
  OrderDetail,
  OrderSummaryItem,
  PickTaskDetail,
  WarehouseOrderSummary,
  WarehouseShipmentDetail,
} from "../types/orders";

export async function submitCheckout(payload: {
  address_id: string;
  payment_provider?: "upi_mock";
  idempotencyKey: string;
}): Promise<CheckoutResult> {
  const { data } = await apiClient.post<CheckoutResult>(
    "/orders/checkout",
    {
      address_id: payload.address_id,
      payment_provider: payload.payment_provider ?? "upi_mock",
    },
    {
      headers: {
        "Idempotency-Key": payload.idempotencyKey,
      },
    }
  );
  return data;
}

export async function confirmSimulatedPayment(
  orderId: string,
  payload: {
    outcome: "succeeded" | "failed";
    payment_method?: string;
    failure_reason?: string;
  }
): Promise<OrderDetail> {
  const { data } = await apiClient.post<OrderDetail>(`/payments/${orderId}/confirm`, payload);
  return data;
}

export async function fetchMyOrders(
  page = 1,
  status?: string
): Promise<PaginatedResponse<OrderSummaryItem>> {
  const { data } = await apiClient.get<PaginatedResponse<OrderSummaryItem>>("/orders", {
    params: { page, page_size: 20, status: status || undefined },
  });
  return data;
}

export async function fetchMyOrderDetail(orderId: string): Promise<OrderDetail> {
  const { data } = await apiClient.get<OrderDetail>(`/orders/${orderId}`);
  return data;
}

export async function cancelMyOrder(orderId: string, reason?: string): Promise<OrderDetail> {
  const { data } = await apiClient.post<OrderDetail>(`/orders/${orderId}/cancel`, {
    reason: reason || null,
  });
  return data;
}

export async function fetchWarehouseOrders(
  warehouseId: string
): Promise<WarehouseOrderSummary[]> {
  const { data } = await apiClient.get<WarehouseOrderSummary[]>(
    `/warehouse/${warehouseId}/orders`
  );
  return data;
}

export async function fetchWarehousePickTasks(
  warehouseId: string,
  status?: string
): Promise<PickTaskDetail[]> {
  const { data } = await apiClient.get<PickTaskDetail[]>(
    `/warehouse/${warehouseId}/pick-tasks`,
    { params: { status: status || undefined } }
  );
  return data;
}

export async function claimWarehousePickTask(
  warehouseId: string,
  pickTaskId: string
): Promise<PickTaskDetail> {
  const { data } = await apiClient.post<PickTaskDetail>(
    `/warehouse/${warehouseId}/pick-tasks/${pickTaskId}/claim`
  );
  return data;
}

export async function completeWarehousePickTask(
  warehouseId: string,
  pickTaskId: string,
  items?: Array<{ pick_task_item_id: string; qty_picked: number }>
): Promise<WarehouseShipmentDetail> {
  const { data } = await apiClient.post<WarehouseShipmentDetail>(
    `/warehouse/${warehouseId}/pick-tasks/${pickTaskId}/complete-pick`,
    items ? { items } : {}
  );
  return data;
}

export async function fetchWarehouseShipments(
  warehouseId: string,
  status?: string
): Promise<WarehouseShipmentDetail[]> {
  const { data } = await apiClient.get<WarehouseShipmentDetail[]>(
    `/warehouse/${warehouseId}/shipments`,
    { params: { status: status || undefined } }
  );
  return data;
}

export async function packWarehouseShipment(
  warehouseId: string,
  shipmentId: string,
  payload: { package_weight_grams: number; package_dimensions_cm?: string | null }
): Promise<WarehouseShipmentDetail> {
  const { data } = await apiClient.post<WarehouseShipmentDetail>(
    `/warehouse/${warehouseId}/shipments/${shipmentId}/pack`,
    payload
  );
  return data;
}

export async function dispatchWarehouseShipment(
  warehouseId: string,
  shipmentId: string,
  payload: { carrier_name: string; awb_tracking_number: string }
): Promise<WarehouseShipmentDetail> {
  const { data } = await apiClient.post<WarehouseShipmentDetail>(
    `/warehouse/${warehouseId}/shipments/${shipmentId}/dispatch`,
    payload
  );
  return data;
}
