export interface SellerWarehouseHub {
  id: string;
  code: string;
  name: string;
  city: string;
}

export interface WarehouseBinItem {
  id: string;
  warehouse_id: string;
  zone_id: string;
  zone_code: string;
  zone_name: string;
  zone_type: string;
  bin_code: string;
  is_pickable: boolean;
  max_weight_kg: string | null;
  is_active: boolean;
}

export interface InboundShipmentLineItem {
  id: string;
  variant_id: string;
  sku_code: string;
  product_title: string;
  variant_label: string;
  requires_expiry: boolean;
  seller_batch_code: string | null;
  expiry_date: string | null;
  expected_qty: number;
  received_good_qty: number;
  received_damaged_qty: number;
  inspection_notes: string | null;
}

export interface InboundShipmentDetail {
  id: string;
  asn_number: string;
  seller_id: string;
  seller_business_name: string;
  warehouse_id: string;
  warehouse_code: string;
  warehouse_name: string;
  status: string;
  carrier_name: string | null;
  tracking_reference: string | null;
  expected_arrival_date: string | null;
  arrived_at: string | null;
  received_by: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
  items: InboundShipmentLineItem[];
}

export interface SellerInboundCreatePayload {
  warehouse_id: string;
  carrier_name?: string | null;
  tracking_reference?: string | null;
  expected_arrival_date?: string | null;
  notes?: string | null;
  submit_immediately?: boolean;
  items: Array<{
    variant_id: string;
    expected_qty: number;
    seller_batch_code?: string | null;
    expiry_date?: string | null;
    inspection_notes?: string | null;
  }>;
}

export interface WarehouseReceiveItemPayload {
  inbound_item_id: string;
  received_good_qty: number;
  received_damaged_qty: number;
  target_bin_id?: string | null;
  quarantine_bin_id?: string | null;
  lot_number?: string | null;
  manufactured_date?: string | null;
  expiry_date?: string | null;
  inspection_notes?: string | null;
}

export interface InventoryBalanceRow {
  id: string;
  seller_id: string;
  seller_business_name: string;
  variant_id: string;
  sku_code: string;
  product_title: string;
  variant_label: string;
  warehouse_id: string;
  warehouse_code: string;
  warehouse_name: string;
  warehouse_city: string;
  bin_id: string;
  bin_code: string;
  zone_code: string;
  zone_type: string;
  is_pickable: boolean;
  lot_id: string;
  lot_number: string;
  manufactured_date: string | null;
  expiry_date: string | null;
  qc_status: string;
  qty_on_hand: number;
  qty_reserved: number;
  available_qty: number;
  is_sellable: boolean;
  updated_at: string;
}

export interface InventoryTotalsSummary {
  total_on_hand: number;
  total_reserved: number;
  total_available: number;
  sellable_available: number;
}

export interface WarehouseInventoryResponse {
  warehouse_id: string;
  warehouse_code: string;
  warehouse_name: string;
  summary: InventoryTotalsSummary;
  items: InventoryBalanceRow[];
}

export interface SellerInventoryResponse {
  seller_id: string;
  summary: InventoryTotalsSummary;
  items: InventoryBalanceRow[];
}

export interface InventoryMovementRow {
  id: string;
  inventory_balance_id: string;
  seller_id: string;
  seller_business_name: string;
  variant_id: string;
  sku_code: string;
  product_title: string;
  variant_label: string;
  warehouse_id: string;
  bin_id: string;
  bin_code: string;
  lot_id: string;
  lot_number: string;
  movement_type: string;
  qty_on_hand_delta: number;
  qty_reserved_delta: number;
  balance_on_hand_after: number;
  balance_reserved_after: number;
  reference_type: string;
  reference_id: string;
  reason: string | null;
  performed_by: string | null;
  performed_by_name: string | null;
  created_at: string;
}
