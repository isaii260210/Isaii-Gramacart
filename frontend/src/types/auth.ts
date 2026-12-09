export type AppRole = "customer" | "seller" | "warehouse_staff" | "admin";

export interface SellerSummary {
  id: string;
  business_name: string;
  onboarding_status: string;
}

export interface AuthMe {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
  preferred_language: "en" | "ta" | "hi";
  is_active: boolean;
  roles: AppRole[];
  seller: SellerSummary | null;
  assigned_warehouse_ids: string[];
}

export interface UserAddress {
  id: string;
  user_id: string;
  label: string;
  recipient_name: string;
  recipient_phone: string;
  address_line1: string;
  address_line2: string | null;
  landmark: string | null;
  city_or_village: string;
  pincode_id: string;
  is_default: boolean;
}

export interface RegisterProfileInput {
  full_name: string;
  phone?: string;
  preferred_language: "en" | "ta" | "hi";
}

export interface CreateAddressInput {
  label: string;
  recipient_name: string;
  recipient_phone: string;
  address_line1: string;
  address_line2?: string | null;
  landmark?: string | null;
  city_or_village: string;
  pincode_id: string;
  is_default: boolean;
}
