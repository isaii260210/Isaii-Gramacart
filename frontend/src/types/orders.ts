export interface PaymentSummary {
  id: string;
  payment_provider: string;
  provider_order_id: string | null;
  provider_payment_id: string | null;
  amount: string;
  currency: string;
  payment_method: string | null;
  status: string;
  failure_reason: string | null;
  paid_at: string | null;
}

export interface CheckoutResult {
  order_id: string;
  order_number: string;
  status: string;
  payment_status: string;
  subtotal_amount: string;
  tax_amount: string;
  shipping_amount: string;
  discount_amount: string;
  total_amount: string;
  currency: string;
  reservation_expires_at: string | null;
  payment: PaymentSummary;
}

export interface OrderSummaryItem {
  id: string;
  order_number: string;
  status: string;
  payment_status: string;
  subtotal_amount: string;
  tax_amount: string;
  shipping_amount: string;
  total_amount: string;
  currency: string;
  item_count: number;
  total_quantity: number;
  placed_at: string | null;
  created_at: string;
}

export interface OrderLineItem {
  id: string;
  listing_id: string;
  variant_id: string;
  seller_id: string;
  product_title_snapshot: string;
  variant_label_snapshot: string;
  sku_snapshot: string;
  seller_name_snapshot: string;
  quantity: number;
  unit_mrp_snapshot: string;
  unit_price_snapshot: string;
  gst_rate_snapshot: string;
  tax_amount: string;
  line_total: string;
  fulfilment_status: string;
}

export interface OrderStatusHistoryEntry {
  id: string;
  from_status: string | null;
  to_status: string;
  notes: string | null;
  created_at: string;
}

export interface ShipmentTrackingEventItem {
  id: string;
  status: string;
  location: string | null;
  description: string;
  event_time: string;
}

export interface ShipmentLineItem {
  id: string;
  order_item_id: string;
  sku_code: string;
  product_title: string;
  variant_label: string;
  lot_id: string;
  lot_number: string;
  quantity: number;
}

export interface CustomerShipmentDetail {
  id: string;
  shipment_number: string;
  warehouse_id: string;
  warehouse_code: string;
  warehouse_name: string;
  status: string;
  carrier_name: string | null;
  awb_tracking_number: string | null;
  packed_at: string | null;
  dispatched_at: string | null;
  delivered_at: string | null;
  items: ShipmentLineItem[];
  tracking_events: ShipmentTrackingEventItem[];
}

export interface OrderDetail {
  id: string;
  order_number: string;
  customer_id: string;
  status: string;
  payment_status: string;
  subtotal_amount: string;
  tax_amount: string;
  shipping_amount: string;
  discount_amount: string;
  total_amount: string;
  currency: string;
  shipping_address_snapshot: {
    label?: string;
    recipient_name?: string;
    recipient_phone?: string;
    address_line1?: string;
    address_line2?: string | null;
    landmark?: string | null;
    city_or_village?: string;
    pincode?: string;
    district_name?: string;
    state_name?: string;
  };
  placed_at: string | null;
  cancelled_at: string | null;
  cancellation_reason: string | null;
  reservation_expires_at: string | null;
  created_at: string;
  payment: PaymentSummary | null;
  items: OrderLineItem[];
  shipments: CustomerShipmentDetail[];
  status_history: OrderStatusHistoryEntry[];
}

export interface WarehouseOrderSummary {
  order_id: string;
  order_number: string;
  order_status: string;
  payment_status: string;
  recipient_name: string | null;
  delivery_city: string | null;
  delivery_pincode: string | null;
  placed_at: string | null;
  pick_task_id: string;
  pick_task_number: string;
  pick_status: string;
  assigned_to_name: string | null;
  total_qty_to_pick: number;
  total_qty_picked: number;
  shipment_id: string | null;
  shipment_number: string | null;
  shipment_status: string | null;
  awb_tracking_number: string | null;
}

export interface PickTaskLineItem {
  id: string;
  order_item_id: string;
  stock_reservation_id: string;
  sku_code: string;
  product_title: string;
  variant_label: string;
  bin_id: string;
  bin_code: string;
  lot_id: string;
  lot_number: string;
  qty_to_pick: number;
  qty_picked: number;
  status: string;
  picked_at: string | null;
}

export interface PickTaskDetail {
  id: string;
  task_number: string;
  order_id: string;
  order_number: string;
  order_status: string;
  warehouse_id: string;
  assigned_to: string | null;
  assigned_to_name: string | null;
  status: string;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  items: PickTaskLineItem[];
}

export interface WarehouseShipmentDetail {
  id: string;
  shipment_number: string;
  order_id: string;
  order_number: string;
  order_status: string;
  warehouse_id: string;
  pick_task_id: string | null;
  status: string;
  recipient_name: string | null;
  delivery_city: string | null;
  delivery_pincode: string | null;
  carrier_name: string | null;
  awb_tracking_number: string | null;
  package_weight_grams: number | null;
  package_dimensions_cm: string | null;
  packed_at: string | null;
  dispatched_at: string | null;
  created_at: string;
  items: ShipmentLineItem[];
  tracking_events: ShipmentTrackingEventItem[];
}
