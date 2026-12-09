export interface WarehouseSummary {
  id: string;
  code: string;
  name: string;
  address_line1: string;
  city: string;
  pincode_id: string;
  contact_phone: string | null;
  is_active: boolean;
}

export interface WarehouseZoneItem {
  id: string;
  warehouse_id: string;
  code: string;
  name: string;
  zone_type: string;
  is_active: boolean;
}

export interface SellerOnboardingStatus {
  id: string;
  business_name: string;
  legal_name: string;
  seller_type: string;
  onboarding_status: string;
  rejection_reason: string | null;
  documents: Array<{
    id: string;
    document_type: string;
    original_filename: string;
    verification_status: string;
    created_at: string;
  }>;
  status_history: Array<{
    id: string;
    from_status: string | null;
    to_status: string;
    reason: string | null;
    created_at: string;
  }>;
}
