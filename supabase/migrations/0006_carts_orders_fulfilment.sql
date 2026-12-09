-- Migration 0006: Carts, Multi-Seller Orders, Stock Reservations, Fulfilment & Reviews
-- Matches docs/database-schema.md (Domain 7, Domain 8, Domain 4.3)

-- 7.1 carts
CREATE TABLE IF NOT EXISTS public.carts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL UNIQUE REFERENCES public.user_profiles(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_carts_set_updated_at
    BEFORE UPDATE ON public.carts
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 7.2 cart_items
CREATE TABLE IF NOT EXISTS public.cart_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cart_id UUID NOT NULL REFERENCES public.carts(id) ON DELETE CASCADE,
    listing_id UUID NOT NULL REFERENCES public.seller_listings(id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_cart_items_quantity CHECK (quantity > 0),
    CONSTRAINT uq_cart_items_cart_listing UNIQUE (cart_id, listing_id)
);

CREATE TRIGGER trg_cart_items_set_updated_at
    BEFORE UPDATE ON public.cart_items
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 7.3 orders
CREATE TABLE IF NOT EXISTS public.orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_number VARCHAR(40) NOT NULL UNIQUE,
    customer_id UUID NOT NULL REFERENCES public.user_profiles(id) ON DELETE RESTRICT,
    idempotency_key VARCHAR(128) NOT NULL,
    shipping_address_snapshot JSONB NOT NULL,
    delivery_pincode_id UUID NOT NULL REFERENCES public.pincodes(id) ON DELETE RESTRICT,
    status VARCHAR(30) NOT NULL DEFAULT 'pending_payment',
    payment_status VARCHAR(30) NOT NULL DEFAULT 'pending',
    subtotal_amount NUMERIC(12, 2) NOT NULL,
    tax_amount NUMERIC(12, 2) NOT NULL,
    shipping_amount NUMERIC(12, 2) NOT NULL,
    discount_amount NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    total_amount NUMERIC(12, 2) NOT NULL,
    currency CHAR(3) NOT NULL DEFAULT 'INR',
    placed_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    cancellation_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_orders_customer_idempotency UNIQUE (customer_id, idempotency_key),
    CONSTRAINT chk_orders_status CHECK (
        status IN (
            'pending_payment', 'confirmed', 'processing', 'partially_shipped',
            'shipped', 'delivered', 'cancelled', 'payment_failed', 'refunded'
        )
    ),
    CONSTRAINT chk_orders_payment_status CHECK (
        payment_status IN ('pending', 'authorized', 'paid', 'failed', 'partially_refunded', 'refunded')
    ),
    CONSTRAINT chk_orders_subtotal CHECK (subtotal_amount >= 0),
    CONSTRAINT chk_orders_tax CHECK (tax_amount >= 0),
    CONSTRAINT chk_orders_shipping CHECK (shipping_amount >= 0),
    CONSTRAINT chk_orders_discount CHECK (discount_amount >= 0),
    CONSTRAINT chk_orders_total CHECK (total_amount >= 0)
);

CREATE INDEX IF NOT EXISTS idx_orders_customer_recent ON public.orders(customer_id, created_at DESC);

CREATE TRIGGER trg_orders_set_updated_at
    BEFORE UPDATE ON public.orders
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 7.4 order_items (multi-seller items + historical price/GST/commission snapshots)
CREATE TABLE IF NOT EXISTS public.order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES public.orders(id) ON DELETE CASCADE,
    listing_id UUID NOT NULL REFERENCES public.seller_listings(id) ON DELETE RESTRICT,
    variant_id UUID NOT NULL REFERENCES public.product_variants(id) ON DELETE RESTRICT,
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE RESTRICT,
    product_title_snapshot VARCHAR(250) NOT NULL,
    variant_label_snapshot VARCHAR(120) NOT NULL,
    sku_snapshot VARCHAR(64) NOT NULL,
    seller_name_snapshot VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_mrp_snapshot NUMERIC(12, 2) NOT NULL,
    unit_price_snapshot NUMERIC(12, 2) NOT NULL,
    gst_rate_snapshot NUMERIC(5, 2) NOT NULL,
    tax_amount NUMERIC(12, 2) NOT NULL,
    line_total NUMERIC(12, 2) NOT NULL,
    commission_rate_snapshot NUMERIC(5, 2) NOT NULL,
    commission_amount NUMERIC(12, 2) NOT NULL,
    seller_net_amount NUMERIC(12, 2) NOT NULL,
    fulfilment_status VARCHAR(30) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_order_items_qty CHECK (quantity > 0),
    CONSTRAINT chk_order_items_mrp CHECK (unit_mrp_snapshot > 0),
    CONSTRAINT chk_order_items_price CHECK (unit_price_snapshot > 0),
    CONSTRAINT chk_order_items_gst CHECK (gst_rate_snapshot >= 0),
    CONSTRAINT chk_order_items_tax CHECK (tax_amount >= 0),
    CONSTRAINT chk_order_items_line_total CHECK (line_total > 0),
    CONSTRAINT chk_order_items_comm_rate CHECK (commission_rate_snapshot >= 0),
    CONSTRAINT chk_order_items_comm_amt CHECK (commission_amount >= 0),
    CONSTRAINT chk_order_items_seller_net CHECK (seller_net_amount >= 0),
    CONSTRAINT chk_order_items_fulfilment CHECK (
        fulfilment_status IN ('pending', 'allocated', 'picking', 'packed', 'shipped', 'delivered', 'cancelled', 'returned')
    )
);

CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON public.order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_seller ON public.order_items(seller_id, created_at DESC);

CREATE TRIGGER trg_order_items_set_updated_at
    BEFORE UPDATE ON public.order_items
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 7.5 order_status_history (append-only)
CREATE TABLE IF NOT EXISTS public.order_status_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES public.orders(id) ON DELETE CASCADE,
    from_status VARCHAR(30),
    to_status VARCHAR(30) NOT NULL,
    notes TEXT,
    changed_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_order_status_history_order ON public.order_status_history(order_id, created_at DESC);

-- 6.9 stock_reservations (15-minute reservation TTL for pending checkouts)
CREATE TABLE IF NOT EXISTS public.stock_reservations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES public.orders(id) ON DELETE CASCADE,
    order_item_id UUID NOT NULL REFERENCES public.order_items(id) ON DELETE CASCADE,
    inventory_balance_id UUID NOT NULL REFERENCES public.inventory_balances(id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL,
    status VARCHAR(25) NOT NULL DEFAULT 'active',
    expires_at TIMESTAMPTZ,
    released_at TIMESTAMPTZ,
    release_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_stock_reservations_qty CHECK (quantity > 0),
    CONSTRAINT chk_stock_reservations_status CHECK (
        status IN ('active', 'committed', 'picked', 'released', 'expired')
    )
);

CREATE INDEX IF NOT EXISTS idx_stock_reservations_expiry
    ON public.stock_reservations(expires_at) WHERE status = 'active';
CREATE INDEX IF NOT EXISTS idx_stock_reservations_order ON public.stock_reservations(order_id);

CREATE TRIGGER trg_stock_reservations_set_updated_at
    BEFORE UPDATE ON public.stock_reservations
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 8.1 pick_tasks
CREATE TABLE IF NOT EXISTS public.pick_tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_number VARCHAR(40) NOT NULL UNIQUE,
    order_id UUID NOT NULL REFERENCES public.orders(id) ON DELETE RESTRICT,
    warehouse_id UUID NOT NULL REFERENCES public.warehouses(id) ON DELETE RESTRICT,
    assigned_to UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    status VARCHAR(25) NOT NULL DEFAULT 'queued',
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_pick_tasks_status CHECK (
        status IN ('queued', 'assigned', 'picking', 'picked', 'cancelled')
    ),
    CONSTRAINT uq_pick_tasks_order_warehouse UNIQUE (order_id, warehouse_id)
);

CREATE INDEX IF NOT EXISTS idx_pick_tasks_wh_status ON public.pick_tasks(warehouse_id, status);

CREATE TRIGGER trg_pick_tasks_set_updated_at
    BEFORE UPDATE ON public.pick_tasks
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 8.2 pick_task_items
CREATE TABLE IF NOT EXISTS public.pick_task_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    pick_task_id UUID NOT NULL REFERENCES public.pick_tasks(id) ON DELETE CASCADE,
    order_item_id UUID NOT NULL REFERENCES public.order_items(id) ON DELETE RESTRICT,
    stock_reservation_id UUID NOT NULL UNIQUE REFERENCES public.stock_reservations(id) ON DELETE RESTRICT,
    bin_id UUID NOT NULL REFERENCES public.warehouse_bins(id) ON DELETE RESTRICT,
    lot_id UUID NOT NULL REFERENCES public.inventory_lots(id) ON DELETE RESTRICT,
    qty_to_pick INTEGER NOT NULL,
    qty_picked INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    picked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_pick_task_items_to_pick CHECK (qty_to_pick > 0),
    CONSTRAINT chk_pick_task_items_picked CHECK (qty_picked >= 0 AND qty_picked <= qty_to_pick),
    CONSTRAINT chk_pick_task_items_status CHECK (status IN ('pending', 'picked', 'short_picked'))
);

CREATE TRIGGER trg_pick_task_items_set_updated_at
    BEFORE UPDATE ON public.pick_task_items
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 8.3 shipments (supports multiple warehouse shipments per customer order)
CREATE TABLE IF NOT EXISTS public.shipments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shipment_number VARCHAR(40) NOT NULL UNIQUE,
    order_id UUID NOT NULL REFERENCES public.orders(id) ON DELETE RESTRICT,
    warehouse_id UUID NOT NULL REFERENCES public.warehouses(id) ON DELETE RESTRICT,
    pick_task_id UUID REFERENCES public.pick_tasks(id) ON DELETE SET NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pending_pack',
    carrier_name VARCHAR(100),
    awb_tracking_number VARCHAR(100),
    package_weight_grams INTEGER,
    package_dimensions_cm VARCHAR(60),
    packed_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    packed_at TIMESTAMPTZ,
    dispatched_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    dispatched_at TIMESTAMPTZ,
    delivered_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_shipments_status CHECK (
        status IN (
            'pending_pack', 'packed', 'ready_for_dispatch', 'dispatched',
            'in_transit', 'out_for_delivery', 'delivered',
            'delivery_failed', 'returned_to_origin', 'cancelled'
        )
    ),
    CONSTRAINT chk_shipments_weight CHECK (package_weight_grams IS NULL OR package_weight_grams > 0)
);

CREATE INDEX IF NOT EXISTS idx_shipments_order_id ON public.shipments(order_id);
CREATE INDEX IF NOT EXISTS idx_shipments_wh_status ON public.shipments(warehouse_id, status);

CREATE TRIGGER trg_shipments_set_updated_at
    BEFORE UPDATE ON public.shipments
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 8.4 shipment_items
CREATE TABLE IF NOT EXISTS public.shipment_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shipment_id UUID NOT NULL REFERENCES public.shipments(id) ON DELETE CASCADE,
    order_item_id UUID NOT NULL REFERENCES public.order_items(id) ON DELETE RESTRICT,
    lot_id UUID NOT NULL REFERENCES public.inventory_lots(id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_shipment_items_qty CHECK (quantity > 0),
    CONSTRAINT uq_shipment_items_lot UNIQUE (shipment_id, order_item_id, lot_id)
);

-- 8.5 shipment_tracking_events (append-only)
CREATE TABLE IF NOT EXISTS public.shipment_tracking_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shipment_id UUID NOT NULL REFERENCES public.shipments(id) ON DELETE CASCADE,
    status VARCHAR(30) NOT NULL,
    location VARCHAR(150),
    description TEXT NOT NULL,
    event_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    recorded_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_shipment_tracking_events_shipment
    ON public.shipment_tracking_events(shipment_id, event_time DESC);

-- 4.3 product_reviews (placed after order_items to enforce verified purchase FK)
CREATE TABLE IF NOT EXISTS public.product_reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    catalog_product_id UUID NOT NULL REFERENCES public.catalog_products(id) ON DELETE CASCADE,
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    order_item_id UUID NOT NULL UNIQUE REFERENCES public.order_items(id) ON DELETE RESTRICT,
    customer_id UUID NOT NULL REFERENCES public.user_profiles(id) ON DELETE CASCADE,
    rating SMALLINT NOT NULL,
    title VARCHAR(150),
    comment TEXT,
    is_visible BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_product_reviews_rating CHECK (rating BETWEEN 1 AND 5)
);

CREATE INDEX IF NOT EXISTS idx_product_reviews_product ON public.product_reviews(catalog_product_id) WHERE is_visible = TRUE;

CREATE TRIGGER trg_product_reviews_set_updated_at
    BEFORE UPDATE ON public.product_reviews
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
