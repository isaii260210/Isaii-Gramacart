-- Migration 0005: Warehouse Inbound Shipments, Lot Traceability, Stock Balances & Movement Ledger
-- Matches docs/database-schema.md (Domain 6.4-6.8)

-- 6.4 inbound_shipments
CREATE TABLE IF NOT EXISTS public.inbound_shipments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    asn_number VARCHAR(40) NOT NULL UNIQUE,
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE RESTRICT,
    warehouse_id UUID NOT NULL REFERENCES public.warehouses(id) ON DELETE RESTRICT,
    status VARCHAR(30) NOT NULL DEFAULT 'draft',
    carrier_name VARCHAR(100),
    tracking_reference VARCHAR(100),
    expected_arrival_date DATE,
    arrived_at TIMESTAMPTZ,
    received_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_inbound_shipments_status CHECK (
        status IN ('draft', 'submitted', 'in_transit', 'arrived', 'inspecting', 'received_partial', 'received_complete', 'cancelled')
    )
);

CREATE INDEX IF NOT EXISTS idx_inbound_shipments_wh_status ON public.inbound_shipments(warehouse_id, status);
CREATE INDEX IF NOT EXISTS idx_inbound_shipments_seller ON public.inbound_shipments(seller_id, created_at DESC);

CREATE TRIGGER trg_inbound_shipments_set_updated_at
    BEFORE UPDATE ON public.inbound_shipments
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 6.5 inbound_shipment_items (FK to production_orders is added in 0008_manufacturing_erp.sql)
CREATE TABLE IF NOT EXISTS public.inbound_shipment_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    inbound_shipment_id UUID NOT NULL REFERENCES public.inbound_shipments(id) ON DELETE CASCADE,
    variant_id UUID NOT NULL REFERENCES public.product_variants(id) ON DELETE RESTRICT,
    production_order_id UUID,
    seller_batch_code VARCHAR(64),
    expiry_date DATE,
    expected_qty INTEGER NOT NULL,
    received_good_qty INTEGER NOT NULL DEFAULT 0,
    received_damaged_qty INTEGER NOT NULL DEFAULT 0,
    inspection_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_inbound_items_expected CHECK (expected_qty > 0),
    CONSTRAINT chk_inbound_items_good CHECK (received_good_qty >= 0),
    CONSTRAINT chk_inbound_items_damaged CHECK (received_damaged_qty >= 0)
);

CREATE INDEX IF NOT EXISTS idx_inbound_items_shipment ON public.inbound_shipment_items(inbound_shipment_id);

CREATE TRIGGER trg_inbound_shipment_items_set_updated_at
    BEFORE UPDATE ON public.inbound_shipment_items
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 6.6 inventory_lots
CREATE TABLE IF NOT EXISTS public.inventory_lots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lot_number VARCHAR(64) NOT NULL UNIQUE,
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE RESTRICT,
    variant_id UUID NOT NULL REFERENCES public.product_variants(id) ON DELETE RESTRICT,
    warehouse_id UUID NOT NULL REFERENCES public.warehouses(id) ON DELETE RESTRICT,
    inbound_shipment_item_id UUID REFERENCES public.inbound_shipment_items(id) ON DELETE SET NULL,
    manufactured_date DATE,
    expiry_date DATE,
    qc_status VARCHAR(20) NOT NULL DEFAULT 'passed',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_inventory_lots_qc CHECK (
        qc_status IN ('pending', 'passed', 'quarantined', 'expired', 'damaged')
    ),
    CONSTRAINT uq_inventory_lots_ownership UNIQUE (id, seller_id, variant_id, warehouse_id)
);

CREATE INDEX IF NOT EXISTS idx_inventory_lots_lookup
    ON public.inventory_lots(seller_id, variant_id, warehouse_id, qc_status);

CREATE TRIGGER trg_inventory_lots_set_updated_at
    BEFORE UPDATE ON public.inventory_lots
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 6.7 inventory_balances (strict seller + variant + warehouse + bin + lot isolation)
CREATE TABLE IF NOT EXISTS public.inventory_balances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE RESTRICT,
    variant_id UUID NOT NULL REFERENCES public.product_variants(id) ON DELETE RESTRICT,
    warehouse_id UUID NOT NULL REFERENCES public.warehouses(id) ON DELETE RESTRICT,
    bin_id UUID NOT NULL REFERENCES public.warehouse_bins(id) ON DELETE RESTRICT,
    lot_id UUID NOT NULL REFERENCES public.inventory_lots(id) ON DELETE RESTRICT,
    qty_on_hand INTEGER NOT NULL DEFAULT 0,
    qty_reserved INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_inventory_balances_on_hand CHECK (qty_on_hand >= 0),
    CONSTRAINT chk_inventory_balances_reserved CHECK (qty_reserved >= 0 AND qty_reserved <= qty_on_hand),
    CONSTRAINT uq_inventory_balances_key UNIQUE (seller_id, variant_id, warehouse_id, bin_id, lot_id),
    CONSTRAINT fk_inventory_balances_bin_warehouse
        FOREIGN KEY (bin_id, warehouse_id) REFERENCES public.warehouse_bins(id, warehouse_id) ON DELETE RESTRICT,
    CONSTRAINT fk_inventory_balances_lot_ownership
        FOREIGN KEY (lot_id, seller_id, variant_id, warehouse_id)
        REFERENCES public.inventory_lots(id, seller_id, variant_id, warehouse_id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_inventory_alloc_lookup
    ON public.inventory_balances(seller_id, variant_id, warehouse_id)
    WHERE (qty_on_hand - qty_reserved) > 0;

CREATE TRIGGER trg_inventory_balances_set_updated_at
    BEFORE UPDATE ON public.inventory_balances
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 6.8 inventory_movements (immutable append-only movement ledger)
CREATE TABLE IF NOT EXISTS public.inventory_movements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    inventory_balance_id UUID NOT NULL REFERENCES public.inventory_balances(id) ON DELETE RESTRICT,
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE RESTRICT,
    variant_id UUID NOT NULL REFERENCES public.product_variants(id) ON DELETE RESTRICT,
    warehouse_id UUID NOT NULL REFERENCES public.warehouses(id) ON DELETE RESTRICT,
    bin_id UUID NOT NULL REFERENCES public.warehouse_bins(id) ON DELETE RESTRICT,
    lot_id UUID NOT NULL REFERENCES public.inventory_lots(id) ON DELETE RESTRICT,
    movement_type VARCHAR(30) NOT NULL,
    qty_on_hand_delta INTEGER NOT NULL,
    qty_reserved_delta INTEGER NOT NULL DEFAULT 0,
    balance_on_hand_after INTEGER NOT NULL,
    balance_reserved_after INTEGER NOT NULL,
    reference_type VARCHAR(40) NOT NULL,
    reference_id UUID NOT NULL,
    reason TEXT,
    performed_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_inventory_movements_type CHECK (
        movement_type IN (
            'inbound_receive', 'putaway_in', 'putaway_out',
            'bin_transfer_in', 'bin_transfer_out',
            'reserve', 'release_reservation', 'pick_dispatch',
            'return_restock', 'damage_writeoff', 'cycle_count_adjustment'
        )
    ),
    CONSTRAINT chk_inventory_movements_on_hand_after CHECK (balance_on_hand_after >= 0),
    CONSTRAINT chk_inventory_movements_reserved_after CHECK (
        balance_reserved_after >= 0 AND balance_reserved_after <= balance_on_hand_after
    )
);

CREATE INDEX IF NOT EXISTS idx_inventory_movements_wh_recent
    ON public.inventory_movements(warehouse_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_inventory_movements_ref
    ON public.inventory_movements(reference_type, reference_id);
