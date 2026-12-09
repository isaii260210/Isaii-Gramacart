import { apiClient } from "./apiClient";
import type {
  AdminSellerDetail,
  AdminSellerListItem,
  DocumentType,
  SellerDocumentDetail,
  SellerOnboardingDetail,
  SellerOnboardingUpsertInput,
} from "../types/sellerOnboarding";

export async function fetchMyOnboardingDetail(): Promise<SellerOnboardingDetail> {
  const { data } = await apiClient.get<SellerOnboardingDetail>("/seller/onboarding/status");
  return data;
}

export async function saveSellerOnboarding(
  payload: SellerOnboardingUpsertInput
): Promise<SellerOnboardingDetail> {
  const { data } = await apiClient.post<SellerOnboardingDetail>("/seller/onboarding", payload);
  return data;
}

export async function requestDocumentUploadUrl(payload: {
  document_type: DocumentType;
  filename: string;
  mime_type: string;
  file_size_bytes: number;
}): Promise<{
  storage_bucket: string;
  storage_path: string;
  upload_url: string;
  expires_in: number;
}> {
  const { data } = await apiClient.post("/seller/documents/upload-url", payload);
  return data;
}

export async function registerSellerDocument(payload: {
  document_type: DocumentType;
  storage_path: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
}): Promise<SellerDocumentDetail> {
  const { data } = await apiClient.post<SellerDocumentDetail>("/seller/documents", payload);
  return data;
}

export async function fetchDocumentDownloadUrl(documentId: string): Promise<string> {
  const { data } = await apiClient.get<{ download_url: string }>(
    `/seller/documents/${documentId}/download-url`
  );
  return data.download_url;
}

export async function submitSellerOnboarding(): Promise<SellerOnboardingDetail> {
  const { data } = await apiClient.post<SellerOnboardingDetail>("/seller/onboarding/submit");
  return data;
}

export async function fetchAdminSellers(statusFilter?: string): Promise<AdminSellerListItem[]> {
  const { data } = await apiClient.get<AdminSellerListItem[]>("/admin/sellers", {
    params: { onboarding_status: statusFilter || undefined },
  });
  return data;
}

export async function fetchAdminSellerDetail(sellerId: string): Promise<AdminSellerDetail> {
  const { data } = await apiClient.get<AdminSellerDetail>(`/admin/sellers/${sellerId}`);
  return data;
}

export async function reviewAdminSellerDocument(
  sellerId: string,
  documentId: string,
  verification_status: "verified" | "rejected",
  reviewer_notes?: string
): Promise<SellerDocumentDetail> {
  const { data } = await apiClient.patch<SellerDocumentDetail>(
    `/admin/sellers/${sellerId}/documents/${documentId}`,
    { verification_status, reviewer_notes: reviewer_notes || null }
  );
  return data;
}

export async function decideAdminSeller(
  sellerId: string,
  decision: "under_review" | "approved" | "rejected" | "suspended",
  reason?: string
): Promise<AdminSellerDetail> {
  const { data } = await apiClient.post<AdminSellerDetail>(`/admin/sellers/${sellerId}/decision`, {
    decision,
    reason: reason || null,
  });
  return data;
}
