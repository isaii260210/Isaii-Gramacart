export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface StateItem {
  id: string;
  code: string;
  name: string;
  gst_state_code: string;
  is_launch_active: boolean;
}

export interface DistrictItem {
  id: string;
  state_id: string;
  name: string;
  code: string | null;
  is_active: boolean;
}

export interface ServiceabilityHub {
  warehouse_id: string;
  warehouse_code: string;
  warehouse_name: string;
  warehouse_city: string;
  priority: number;
  estimated_delivery_days: number;
  base_shipping_fee: string;
}

export interface PincodeLookup {
  id: string;
  code: string;
  locality_name: string;
  is_serviceable: boolean;
  district: DistrictItem;
  state: StateItem;
  primary_warehouse: ServiceabilityHub | null;
}
