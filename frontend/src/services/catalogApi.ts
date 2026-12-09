import { apiClient } from "./apiClient";
import type { PaginatedResponse } from "../types/geography";
import type {
  CatalogProposalInput,
  CategoryItem,
  ProductDetailResponse,
  ProductReviewItem,
  SellerCatalogProductSummary,
  SellerListingCreateInput,
  SellerListingItem,
  StorefrontProductCard,
} from "../types/catalog";

export interface ProductQueryFilters {
  q?: string;
  category_id?: string;
  district_id?: string;
  min_price?: number;
  max_price?: number;
  in_stock_only?: boolean;
  pincode?: string;
  sort?: "relevance" | "price_asc" | "price_desc" | "rating";
  page?: number;
  page_size?: number;
}

export async function fetchCategories(): Promise<CategoryItem[]> {
  const { data } = await apiClient.get<CategoryItem[]>("/catalog/categories");
  return data;
}

export async function fetchStorefrontProducts(
  filters: ProductQueryFilters
): Promise<PaginatedResponse<StorefrontProductCard>> {
  const { data } = await apiClient.get<PaginatedResponse<StorefrontProductCard>>("/catalog/products", {
    params: {
      q: filters.q || undefined,
      category_id: filters.category_id || undefined,
      district_id: filters.district_id || undefined,
      min_price: filters.min_price,
      max_price: filters.max_price,
      in_stock_only: filters.in_stock_only ?? false,
      pincode: filters.pincode || undefined,
      sort: filters.sort ?? "relevance",
      page: filters.page ?? 1,
      page_size: filters.page_size ?? 12,
    },
  });
  return data;
}

export async function fetchProductDetail(
  idOrSlug: string,
  pincode?: string
): Promise<ProductDetailResponse> {
  const { data } = await apiClient.get<ProductDetailResponse>(
    `/catalog/products/${encodeURIComponent(idOrSlug)}`,
    { params: { pincode: pincode || undefined } }
  );
  return data;
}

export async function fetchProductReviews(
  productId: string,
  page = 1
): Promise<PaginatedResponse<ProductReviewItem>> {
  const { data } = await apiClient.get<PaginatedResponse<ProductReviewItem>>(
    `/catalog/products/${productId}/reviews`,
    { params: { page, page_size: 10 } }
  );
  return data;
}

export async function searchSharedCatalogForSeller(
  q?: string
): Promise<SellerCatalogProductSummary[]> {
  const { data } = await apiClient.get<SellerCatalogProductSummary[]>("/seller/catalog/search", {
    params: { q: q || undefined },
  });
  return data;
}

export async function proposeCatalogProduct(
  payload: CatalogProposalInput
): Promise<SellerCatalogProductSummary> {
  const { data } = await apiClient.post<SellerCatalogProductSummary>(
    "/seller/catalog/proposals",
    payload
  );
  return data;
}

export async function fetchSellerListings(): Promise<SellerListingItem[]> {
  const { data } = await apiClient.get<SellerListingItem[]>("/seller/listings");
  return data;
}

export async function createSellerListing(
  payload: SellerListingCreateInput
): Promise<SellerListingItem> {
  const { data } = await apiClient.post<SellerListingItem>("/seller/listings", payload);
  return data;
}

export async function updateSellerListing(
  listingId: string,
  payload: Partial<{
    mrp: number;
    selling_price: number;
    min_order_qty: number;
    max_order_qty: number;
    is_active: boolean;
  }>
): Promise<SellerListingItem> {
  const { data } = await apiClient.patch<SellerListingItem>(`/seller/listings/${listingId}`, payload);
  return data;
}

export async function fetchAdminCategories(): Promise<CategoryItem[]> {
  const { data } = await apiClient.get<CategoryItem[]>("/admin/catalog/categories");
  return data;
}

export async function createAdminCategory(payload: {
  name: string;
  description?: string;
  default_gst_rate: number;
  default_commission_rate: number;
}): Promise<CategoryItem> {
  const { data } = await apiClient.post<CategoryItem>("/admin/catalog/categories", payload);
  return data;
}

export async function updateAdminCategory(
  categoryId: string,
  payload: Partial<{
    name: string;
    description: string;
    default_gst_rate: number;
    default_commission_rate: number;
    is_active: boolean;
  }>
): Promise<CategoryItem> {
  const { data } = await apiClient.patch<CategoryItem>(
    `/admin/catalog/categories/${categoryId}`,
    payload
  );
  return data;
}

export async function fetchPendingCatalogProducts(): Promise<SellerCatalogProductSummary[]> {
  const { data } = await apiClient.get<SellerCatalogProductSummary[]>(
    "/admin/catalog/products/pending"
  );
  return data;
}

export async function moderateCatalogProduct(
  productId: string,
  moderation_status: "approved" | "rejected" | "archived",
  moderation_notes?: string
): Promise<SellerCatalogProductSummary> {
  const { data } = await apiClient.patch<SellerCatalogProductSummary>(
    `/admin/catalog/products/${productId}/moderation`,
    { moderation_status, moderation_notes: moderation_notes || null }
  );
  return data;
}

export async function fetchPendingSellerListings(): Promise<SellerListingItem[]> {
  const { data } = await apiClient.get<SellerListingItem[]>("/admin/listings/pending");
  return data;
}

export async function approveSellerListing(
  listingId: string,
  approval_status: "approved" | "rejected" | "suspended",
  rejection_reason?: string
): Promise<SellerListingItem> {
  const { data } = await apiClient.patch<SellerListingItem>(
    `/admin/listings/${listingId}/approval`,
    { approval_status, rejection_reason: rejection_reason || null }
  );
  return data;
}
