export type SellerType =
  | "individual_artisan"
  | "fpo_cooperative"
  | "shg_collective"
  | "msme_manufacturer"
  | "wholesaler";

export type DocumentType =
  | "pan_card"
  | "gst_certificate"
  | "udyam_certificate"
  | "fssai_license"
  | "bank_cancelled_cheque"
  | "aadhaar_masked"
  | "fpo_registration"
  | "other";

export interface SellerDocumentDetail {
  id: string;
  document_type: DocumentType;
  storage_bucket: string;
  storage_path: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  verification_status: string;
  reviewer_notes: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface SellerStatusHistoryItem {
  id: string;
  from_status: string | null;
  to_status: string;
  reason: string | null;
  created_at: string;
}

export interface SellerOnboardingDetail {
  id: string;
  business_name: string;
  legal_name: string;
  seller_type: SellerType;
  gstin: string | null;
  pan_number: string;
  udyam_registration_no: string | null;
  fssai_license_no: string | null;
  bank_account_holder: string;
  bank_account_number_last4: string;
  bank_ifsc_code: string;
  origin_address: string;
  origin_pincode_id: string;
  onboarding_status: string;
  rejection_reason: string | null;
  approved_at: string | null;
  documents: SellerDocumentDetail[];
  status_history: SellerStatusHistoryItem[];
}

export interface SellerOnboardingUpsertInput {
  business_name: string;
  legal_name: string;
  seller_type: SellerType;
  gstin?: string | null;
  pan_number: string;
  udyam_registration_no?: string | null;
  fssai_license_no?: string | null;
  bank_account_holder: string;
  bank_account_number?: string | null;
  bank_ifsc_code: string;
  origin_address: string;
  origin_pincode_id: string;
}

export interface AdminSellerListItem {
  id: string;
  user_id: string;
  applicant_name: string;
  applicant_email: string;
  business_name: string;
  legal_name: string;
  seller_type: string;
  onboarding_status: string;
  document_count: number;
  created_at: string;
  updated_at: string;
}

export interface AdminSellerDetail extends SellerOnboardingDetail {
  user_id: string;
  applicant_name: string;
  applicant_email: string;
  applicant_phone: string | null;
}
