export interface CategoryItem {
  id: string;
  parent_id: string | null;
  name: string;
  slug: string;
  description: string | null;
  default_gst_rate: string;
  default_commission_rate: string;
  is_active: boolean;
}

export interface OfferComparisonItem {
  listing_id: string;
  seller_id: string;
  seller_name: string;
  seller_district: string | null;
  seller_sku: string | null;
  mrp: string;
  selling_price: string;
  min_order_qty: number;
  max_order_qty: number;
  available_qty: number;
  estimated_delivery_days: number | null;
}

export interface ProductVariantDetail {
  id: string;
  sku_code: string;
  variant_label: string;
  unit_of_measure: string;
  net_quantity: string;
  gross_weight_grams: number;
  barcode_ean: string | null;
  variant_attributes: Record<string, unknown>;
  offers: OfferComparisonItem[];
}

export interface StorefrontProductCard {
  id: string;
  title: string;
  slug: string;
  brand_or_gi_tag: string | null;
  category_id: string;
  category_name: string;
  origin_district_id: string | null;
  origin_district_name: string | null;
  primary_image_path: string | null;
  gst_rate: string;
  lowest_price: string | null;
  highest_mrp: string | null;
  offer_count: number;
  variant_count: number;
  total_available_qty: number;
  average_rating: number | null;
  review_count: number;
  estimated_delivery_days: number | null;
}

export interface ProductDetailResponse {
  id: string;
  category_id: string;
  category_name: string;
  title: string;
  slug: string;
  brand_or_gi_tag: string | null;
  description: string;
  hsn_code: string;
  gst_rate: string;
  origin_district_id: string | null;
  origin_district_name: string | null;
  attributes: Record<string, unknown>;
  primary_image_path: string | null;
  gallery_image_paths: string[];
  average_rating: number | null;
  review_count: number;
  variants: ProductVariantDetail[];
}

export interface ProductReviewItem {
  id: string;
  catalog_product_id: string;
  seller_id: string;
  rating: number;
  title: string | null;
  comment: string | null;
  created_at: string;
}

export interface SellerCatalogVariantSummary {
  id: string;
  sku_code: string;
  variant_label: string;
  unit_of_measure: string;
  net_quantity: string;
  gross_weight_grams: number;
  is_active: boolean;
}

export interface SellerCatalogProductSummary {
  id: string;
  category_id: string;
  category_name: string;
  title: string;
  slug: string;
  brand_or_gi_tag: string | null;
  description: string;
  hsn_code: string;
  gst_rate: string;
  moderation_status: string;
  moderation_notes: string | null;
  is_active: boolean;
  created_at: string;
  variants: SellerCatalogVariantSummary[];
}

export interface SellerListingItem {
  id: string;
  seller_id: string;
  seller_business_name: string | null;
  variant_id: string;
  variant_sku_code: string;
  variant_label: string;
  product_id: string;
  product_title: string;
  product_slug: string;
  seller_sku: string | null;
  mrp: string;
  selling_price: string;
  min_order_qty: number;
  max_order_qty: number;
  approval_status: string;
  is_active: boolean;
  rejection_reason: string | null;
  created_at: string;
}

export interface CatalogProposalInput {
  category_id: string;
  title: string;
  brand_or_gi_tag?: string | null;
  description: string;
  hsn_code: string;
  gst_rate: number;
  origin_district_id?: string | null;
  variants: Array<{
    sku_code: string;
    variant_label: string;
    unit_of_measure: string;
    net_quantity: number;
    gross_weight_grams: number;
  }>;
}

export interface SellerListingCreateInput {
  variant_id: string;
  seller_sku?: string | null;
  mrp: number;
  selling_price: number;
  min_order_qty: number;
  max_order_qty: number;
}
