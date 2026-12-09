export interface CartItemDetail {
  id: string;
  listing_id: string;
  variant_id: string;
  product_id: string;
  product_title: string;
  product_slug: string;
  variant_label: string;
  sku_code: string;
  seller_id: string;
  seller_name: string;
  quantity: number;
  min_order_qty: number;
  max_order_qty: number;
  mrp: string;
  unit_price: string;
  gst_rate: string;
  line_subtotal: string;
  line_estimated_gst: string;
  available_qty: number;
  is_available: boolean;
  warning: string | null;
}

export interface CartServiceabilitySummary {
  pincode: string;
  is_serviceable: boolean;
  district_name: string;
  warehouse_code: string | null;
  estimated_delivery_days: number | null;
  estimated_shipping_fee: string | null;
}

export interface CartResponse {
  id: string | null;
  items: CartItemDetail[];
  total_items: number;
  total_quantity: number;
  subtotal_amount: string;
  estimated_tax_amount: string;
  estimated_total_amount: string;
  warnings: string[];
  serviceability: CartServiceabilitySummary | null;
}
