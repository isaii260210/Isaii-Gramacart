-- Migration 0004: Shared Catalog, Product Variants, Seller Listings, and Commission Rules
-- Matches docs/database-schema.md (Domain 4.1-4.2 & Domain 5)

-- 4.1 categories
CREATE TABLE IF NOT EXISTS public.categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parent_id UUID REFERENCES public.categories(id) ON DELETE SET NULL,
    name VARCHAR(120) NOT NULL,
    slug VARCHAR(140) NOT NULL UNIQUE,
    description TEXT,
    default_gst_rate NUMERIC(5, 2) NOT NULL DEFAULT 5.00,
    default_commission_rate NUMERIC(5, 2) NOT NULL DEFAULT 10.00,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_categories_gst CHECK (default_gst_rate >= 0 AND default_gst_rate <= 28),
    CONSTRAINT chk_categories_commission CHECK (default_commission_rate >= 0 AND default_commission_rate <= 50)
);

CREATE TRIGGER trg_categories_set_updated_at
    BEFORE UPDATE ON public.categories
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 4.2 catalog_products (canonical shared catalog, never duplicated per seller)
CREATE TABLE IF NOT EXISTS public.catalog_products (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    category_id UUID NOT NULL REFERENCES public.categories(id) ON DELETE RESTRICT,
    title VARCHAR(250) NOT NULL,
    slug VARCHAR(270) NOT NULL UNIQUE,
    brand_or_gi_tag VARCHAR(120),
    description TEXT NOT NULL,
    hsn_code VARCHAR(8) NOT NULL,
    gst_rate NUMERIC(5, 2) NOT NULL,
    origin_district_id UUID REFERENCES public.districts(id) ON DELETE SET NULL,
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    primary_image_path TEXT,
    gallery_image_paths JSONB NOT NULL DEFAULT '[]'::jsonb,
    moderation_status VARCHAR(30) NOT NULL DEFAULT 'pending',
    moderation_notes TEXT,
    created_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    approved_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_catalog_products_gst CHECK (gst_rate >= 0 AND gst_rate <= 28),
    CONSTRAINT chk_catalog_products_moderation CHECK (
        moderation_status IN ('pending', 'approved', 'rejected', 'archived')
    )
);

CREATE INDEX IF NOT EXISTS idx_catalog_products_active_search
    ON public.catalog_products(category_id, origin_district_id)
    WHERE moderation_status = 'approved' AND is_active = TRUE;

CREATE INDEX IF NOT EXISTS idx_catalog_products_trgm_title
    ON public.catalog_products USING gin (title gin_trgm_ops);

CREATE TRIGGER trg_catalog_products_set_updated_at
    BEFORE UPDATE ON public.catalog_products
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 5.1 product_variants
CREATE TABLE IF NOT EXISTS public.product_variants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    catalog_product_id UUID NOT NULL REFERENCES public.catalog_products(id) ON DELETE CASCADE,
    sku_code VARCHAR(64) NOT NULL UNIQUE,
    variant_label VARCHAR(120) NOT NULL,
    unit_of_measure VARCHAR(20) NOT NULL,
    net_quantity NUMERIC(10, 3) NOT NULL,
    gross_weight_grams INTEGER NOT NULL,
    barcode_ean VARCHAR(32),
    variant_attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_product_variants_uom CHECK (
        unit_of_measure IN ('g', 'kg', 'ml', 'l', 'piece', 'pack', 'set', 'meter')
    ),
    CONSTRAINT chk_product_variants_net_qty CHECK (net_quantity > 0),
    CONSTRAINT chk_product_variants_weight CHECK (gross_weight_grams > 0),
    CONSTRAINT uq_product_variants_label UNIQUE (catalog_product_id, variant_label)
);

CREATE INDEX IF NOT EXISTS idx_product_variants_product_id ON public.product_variants(catalog_product_id);

CREATE TRIGGER trg_product_variants_set_updated_at
    BEFORE UPDATE ON public.product_variants
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 5.2 seller_listings (multi-seller offers on shared variants)
CREATE TABLE IF NOT EXISTS public.seller_listings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    variant_id UUID NOT NULL REFERENCES public.product_variants(id) ON DELETE RESTRICT,
    seller_sku VARCHAR(64),
    mrp NUMERIC(12, 2) NOT NULL,
    selling_price NUMERIC(12, 2) NOT NULL,
    min_order_qty INTEGER NOT NULL DEFAULT 1,
    max_order_qty INTEGER NOT NULL DEFAULT 50,
    approval_status VARCHAR(30) NOT NULL DEFAULT 'pending',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    rejection_reason TEXT,
    approved_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_seller_listings_mrp CHECK (mrp > 0),
    CONSTRAINT chk_seller_listings_price CHECK (selling_price > 0 AND selling_price <= mrp),
    CONSTRAINT chk_seller_listings_min_qty CHECK (min_order_qty >= 1),
    CONSTRAINT chk_seller_listings_max_qty CHECK (max_order_qty >= min_order_qty),
    CONSTRAINT chk_seller_listings_status CHECK (
        approval_status IN ('pending', 'approved', 'rejected', 'suspended')
    ),
    CONSTRAINT uq_seller_listings_seller_variant UNIQUE (seller_id, variant_id)
);

CREATE INDEX IF NOT EXISTS idx_seller_listings_variant_active
    ON public.seller_listings(variant_id, selling_price)
    WHERE approval_status = 'approved' AND is_active = TRUE;

CREATE TRIGGER trg_seller_listings_set_updated_at
    BEFORE UPDATE ON public.seller_listings
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 5.3 commission_rules
CREATE TABLE IF NOT EXISTS public.commission_rules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    category_id UUID REFERENCES public.categories(id) ON DELETE CASCADE,
    seller_id UUID REFERENCES public.sellers(id) ON DELETE CASCADE,
    commission_rate NUMERIC(5, 2) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    effective_to TIMESTAMPTZ,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_commission_rules_rate CHECK (commission_rate >= 0 AND commission_rate <= 50),
    CONSTRAINT chk_commission_rules_window CHECK (effective_to IS NULL OR effective_to > effective_from)
);

CREATE INDEX IF NOT EXISTS idx_commission_rules_lookup
    ON public.commission_rules(seller_id, category_id) WHERE is_active = TRUE;

CREATE TRIGGER trg_commission_rules_set_updated_at
    BEFORE UPDATE ON public.commission_rules
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
