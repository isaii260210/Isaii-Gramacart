-- Migration 0008: Rural Manufacturing ERP (Suppliers, Raw Materials, BOM, Production Orders)
-- Matches docs/database-schema.md (Domains 11 & 12)

-- 11.1 suppliers
CREATE TABLE IF NOT EXISTS public.suppliers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    name VARCHAR(200) NOT NULL,
    contact_person VARCHAR(150),
    phone VARCHAR(20),
    email VARCHAR(255),
    gstin VARCHAR(15),
    address TEXT,
    district_id UUID REFERENCES public.districts(id) ON DELETE SET NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_suppliers_seller ON public.suppliers(seller_id);

CREATE TRIGGER trg_suppliers_set_updated_at
    BEFORE UPDATE ON public.suppliers
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 11.2 raw_materials
CREATE TABLE IF NOT EXISTS public.raw_materials (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    primary_supplier_id UUID REFERENCES public.suppliers(id) ON DELETE SET NULL,
    material_code VARCHAR(50) NOT NULL,
    name VARCHAR(200) NOT NULL,
    unit_of_measure VARCHAR(20) NOT NULL,
    qty_on_hand NUMERIC(12, 3) NOT NULL DEFAULT 0.000,
    reorder_level NUMERIC(12, 3) NOT NULL DEFAULT 0.000,
    unit_cost NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_raw_materials_uom CHECK (
        unit_of_measure IN ('g', 'kg', 'ml', 'l', 'piece', 'meter', 'roll', 'bag')
    ),
    CONSTRAINT chk_raw_materials_qty CHECK (qty_on_hand >= 0),
    CONSTRAINT chk_raw_materials_reorder CHECK (reorder_level >= 0),
    CONSTRAINT chk_raw_materials_cost CHECK (unit_cost >= 0),
    CONSTRAINT uq_raw_materials_seller_code UNIQUE (seller_id, material_code)
);

CREATE TRIGGER trg_raw_materials_set_updated_at
    BEFORE UPDATE ON public.raw_materials
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 11.3 raw_material_purchases
CREATE TABLE IF NOT EXISTS public.raw_material_purchases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    supplier_id UUID NOT NULL REFERENCES public.suppliers(id) ON DELETE RESTRICT,
    raw_material_id UUID NOT NULL REFERENCES public.raw_materials(id) ON DELETE RESTRICT,
    invoice_number VARCHAR(80),
    quantity NUMERIC(12, 3) NOT NULL,
    unit_cost NUMERIC(12, 2) NOT NULL,
    total_cost NUMERIC(12, 2) NOT NULL,
    purchased_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_rm_purchases_qty CHECK (quantity > 0),
    CONSTRAINT chk_rm_purchases_unit_cost CHECK (unit_cost >= 0),
    CONSTRAINT chk_rm_purchases_total_cost CHECK (total_cost >= 0)
);

-- 11.4 raw_material_movements (append-only ERP raw material ledger)
CREATE TABLE IF NOT EXISTS public.raw_material_movements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    raw_material_id UUID NOT NULL REFERENCES public.raw_materials(id) ON DELETE RESTRICT,
    movement_type VARCHAR(30) NOT NULL,
    quantity_delta NUMERIC(12, 3) NOT NULL,
    balance_after NUMERIC(12, 3) NOT NULL,
    reference_type VARCHAR(40) NOT NULL,
    reference_id UUID NOT NULL,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_rm_movements_type CHECK (
        movement_type IN ('purchase_in', 'production_issue', 'wastage_out', 'adjustment')
    ),
    CONSTRAINT chk_rm_movements_balance_after CHECK (balance_after >= 0)
);

CREATE INDEX IF NOT EXISTS idx_rm_movements_material ON public.raw_material_movements(raw_material_id, created_at DESC);

-- 12.1 bom_items
CREATE TABLE IF NOT EXISTS public.bom_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    variant_id UUID NOT NULL REFERENCES public.product_variants(id) ON DELETE RESTRICT,
    raw_material_id UUID NOT NULL REFERENCES public.raw_materials(id) ON DELETE RESTRICT,
    qty_per_unit NUMERIC(12, 3) NOT NULL,
    wastage_percent NUMERIC(5, 2) NOT NULL DEFAULT 0.00,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_bom_items_qty CHECK (qty_per_unit > 0),
    CONSTRAINT chk_bom_items_wastage CHECK (wastage_percent >= 0 AND wastage_percent <= 100),
    CONSTRAINT uq_bom_items_seller_variant_material UNIQUE (seller_id, variant_id, raw_material_id)
);

CREATE TRIGGER trg_bom_items_set_updated_at
    BEFORE UPDATE ON public.bom_items
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 12.2 production_orders
CREATE TABLE IF NOT EXISTS public.production_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    production_number VARCHAR(40) NOT NULL UNIQUE,
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE RESTRICT,
    variant_id UUID NOT NULL REFERENCES public.product_variants(id) ON DELETE RESTRICT,
    planned_qty INTEGER NOT NULL,
    produced_good_qty INTEGER NOT NULL DEFAULT 0,
    rejected_qty INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(25) NOT NULL DEFAULT 'planned',
    target_warehouse_id UUID REFERENCES public.warehouses(id) ON DELETE SET NULL,
    scheduled_start_date DATE,
    scheduled_end_date DATE,
    completed_at TIMESTAMPTZ,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_production_orders_planned CHECK (planned_qty > 0),
    CONSTRAINT chk_production_orders_good CHECK (produced_good_qty >= 0),
    CONSTRAINT chk_production_orders_rejected CHECK (rejected_qty >= 0),
    CONSTRAINT chk_production_orders_status CHECK (
        status IN ('planned', 'in_progress', 'completed', 'cancelled')
    )
);

CREATE INDEX IF NOT EXISTS idx_production_orders_seller ON public.production_orders(seller_id, created_at DESC);

CREATE TRIGGER trg_production_orders_set_updated_at
    BEFORE UPDATE ON public.production_orders
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Wire forward-referenced FK from 0005_inventory_core.sql safely
ALTER TABLE public.inbound_shipment_items
    ADD CONSTRAINT fk_inbound_items_production_order
    FOREIGN KEY (production_order_id) REFERENCES public.production_orders(id) ON DELETE SET NULL;

-- 12.3 production_material_consumptions
CREATE TABLE IF NOT EXISTS public.production_material_consumptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    production_order_id UUID NOT NULL REFERENCES public.production_orders(id) ON DELETE CASCADE,
    raw_material_id UUID NOT NULL REFERENCES public.raw_materials(id) ON DELETE RESTRICT,
    planned_qty NUMERIC(12, 3) NOT NULL,
    actual_consumed_qty NUMERIC(12, 3) NOT NULL DEFAULT 0.000,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_pmc_planned CHECK (planned_qty >= 0),
    CONSTRAINT chk_pmc_actual CHECK (actual_consumed_qty >= 0),
    CONSTRAINT uq_pmc_po_material UNIQUE (production_order_id, raw_material_id)
);

CREATE TRIGGER trg_pmc_set_updated_at
    BEFORE UPDATE ON public.production_material_consumptions
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
