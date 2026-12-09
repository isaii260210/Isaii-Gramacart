-- Migration 0002: Users, Roles, Addresses, and Warehouse Base Structure
-- Matches docs/database-schema.md (Domain 1 & Domain 2.4 & Domain 6.1-6.3)

-- 1.1 user_profiles (1:1 identity link to Supabase auth.users)
CREATE TABLE IF NOT EXISTS public.user_profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    phone VARCHAR(20) UNIQUE,
    preferred_language VARCHAR(10) NOT NULL DEFAULT 'en',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    avatar_storage_path TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_user_profiles_language CHECK (preferred_language IN ('en', 'ta', 'hi'))
);

CREATE TRIGGER trg_user_profiles_set_updated_at
    BEFORE UPDATE ON public.user_profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 1.2 user_roles
CREATE TABLE IF NOT EXISTS public.user_roles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.user_profiles(id) ON DELETE CASCADE,
    role VARCHAR(30) NOT NULL,
    assigned_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_user_roles_role CHECK (role IN ('customer', 'seller', 'admin', 'warehouse_staff')),
    CONSTRAINT uq_user_roles_user_role UNIQUE (user_id, role)
);

CREATE INDEX IF NOT EXISTS idx_user_roles_user_active ON public.user_roles(user_id) WHERE is_active = TRUE;

-- 1.4 user_addresses
CREATE TABLE IF NOT EXISTS public.user_addresses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.user_profiles(id) ON DELETE CASCADE,
    label VARCHAR(50) NOT NULL DEFAULT 'Home',
    recipient_name VARCHAR(150) NOT NULL,
    recipient_phone VARCHAR(20) NOT NULL,
    address_line1 VARCHAR(255) NOT NULL,
    address_line2 VARCHAR(255),
    landmark VARCHAR(150),
    city_or_village VARCHAR(120) NOT NULL,
    pincode_id UUID NOT NULL REFERENCES public.pincodes(id) ON DELETE RESTRICT,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_user_addresses_user_id ON public.user_addresses(user_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_user_addresses_default_per_user
    ON public.user_addresses(user_id) WHERE is_default = TRUE;

CREATE TRIGGER trg_user_addresses_set_updated_at
    BEFORE UPDATE ON public.user_addresses
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 6.1 warehouses
CREATE TABLE IF NOT EXISTS public.warehouses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    address_line1 VARCHAR(255) NOT NULL,
    city VARCHAR(100) NOT NULL,
    pincode_id UUID NOT NULL REFERENCES public.pincodes(id) ON DELETE RESTRICT,
    contact_phone VARCHAR(20),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_warehouses_set_updated_at
    BEFORE UPDATE ON public.warehouses
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 6.2 warehouse_zones
CREATE TABLE IF NOT EXISTS public.warehouse_zones (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    warehouse_id UUID NOT NULL REFERENCES public.warehouses(id) ON DELETE CASCADE,
    code VARCHAR(20) NOT NULL,
    name VARCHAR(100) NOT NULL,
    zone_type VARCHAR(30) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_warehouse_zones_type CHECK (
        zone_type IN ('receiving', 'storage', 'cold_storage', 'quarantine', 'packing', 'dispatch')
    ),
    CONSTRAINT uq_warehouse_zones_code UNIQUE (warehouse_id, code)
);

CREATE TRIGGER trg_warehouse_zones_set_updated_at
    BEFORE UPDATE ON public.warehouse_zones
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 6.3 warehouse_bins
CREATE TABLE IF NOT EXISTS public.warehouse_bins (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    warehouse_id UUID NOT NULL REFERENCES public.warehouses(id) ON DELETE CASCADE,
    zone_id UUID NOT NULL REFERENCES public.warehouse_zones(id) ON DELETE CASCADE,
    bin_code VARCHAR(40) NOT NULL,
    is_pickable BOOLEAN NOT NULL DEFAULT TRUE,
    max_weight_kg NUMERIC(10, 2),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_warehouse_bins_max_weight CHECK (max_weight_kg IS NULL OR max_weight_kg > 0),
    CONSTRAINT uq_warehouse_bins_code UNIQUE (warehouse_id, bin_code),
    CONSTRAINT uq_warehouse_bins_id_warehouse UNIQUE (id, warehouse_id)
);

CREATE TRIGGER trg_warehouse_bins_set_updated_at
    BEFORE UPDATE ON public.warehouse_bins
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 1.3 warehouse_staff_assignments
CREATE TABLE IF NOT EXISTS public.warehouse_staff_assignments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.user_profiles(id) ON DELETE CASCADE,
    warehouse_id UUID NOT NULL REFERENCES public.warehouses(id) ON DELETE CASCADE,
    staff_role VARCHAR(30) NOT NULL DEFAULT 'operator',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_warehouse_staff_role CHECK (
        staff_role IN ('manager', 'receiver', 'picker', 'packer', 'operator')
    ),
    CONSTRAINT uq_warehouse_staff_assignment UNIQUE (user_id, warehouse_id)
);

CREATE INDEX IF NOT EXISTS idx_warehouse_staff_user ON public.warehouse_staff_assignments(user_id) WHERE is_active = TRUE;

CREATE TRIGGER trg_warehouse_staff_assignments_set_updated_at
    BEFORE UPDATE ON public.warehouse_staff_assignments
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 2.4 warehouse_serviceability
CREATE TABLE IF NOT EXISTS public.warehouse_serviceability (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    warehouse_id UUID NOT NULL REFERENCES public.warehouses(id) ON DELETE CASCADE,
    district_id UUID NOT NULL REFERENCES public.districts(id) ON DELETE CASCADE,
    priority INTEGER NOT NULL DEFAULT 1,
    estimated_delivery_days INTEGER NOT NULL DEFAULT 2,
    base_shipping_fee NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_ws_priority CHECK (priority >= 1),
    CONSTRAINT chk_ws_delivery_days CHECK (estimated_delivery_days >= 1),
    CONSTRAINT chk_ws_shipping_fee CHECK (base_shipping_fee >= 0),
    CONSTRAINT uq_warehouse_serviceability UNIQUE (warehouse_id, district_id)
);

CREATE INDEX IF NOT EXISTS idx_ws_district_priority
    ON public.warehouse_serviceability(district_id, priority) WHERE is_active = TRUE;

CREATE TRIGGER trg_warehouse_serviceability_set_updated_at
    BEFORE UPDATE ON public.warehouse_serviceability
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
