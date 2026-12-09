-- Migration 0010: Row-Level Security (RLS) & Private/Public Storage Bucket Policies
-- Matches docs/architecture.md (Section 7 & 8) and docs/database-schema.md (Section 6)
-- Note: Sensitive business writes are mediated behind FastAPI. No permissive USING (true) policies on private tables.

-- ============================================================================
-- Helper SECURITY DEFINER functions (prevent RLS recursion on user_roles / sellers)
-- ============================================================================
CREATE OR REPLACE FUNCTION public.current_user_has_role(target_role TEXT)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.user_roles ur
        WHERE ur.user_id = auth.uid()
          AND ur.role = target_role
          AND ur.is_active = TRUE
    );
$$;

CREATE OR REPLACE FUNCTION public.current_user_seller_id()
RETURNS UUID
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT s.id
    FROM public.sellers s
    WHERE s.user_id = auth.uid()
    LIMIT 1;
$$;

CREATE OR REPLACE FUNCTION public.current_user_assigned_to_warehouse(target_warehouse_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.warehouse_staff_assignments wsa
        WHERE wsa.user_id = auth.uid()
          AND wsa.warehouse_id = target_warehouse_id
          AND wsa.is_active = TRUE
    );
$$;

-- ============================================================================
-- Enable RLS across ALL 56 application tables
-- ============================================================================
ALTER TABLE public.states ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.districts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pincodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_addresses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.warehouses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.warehouse_zones ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.warehouse_bins ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.warehouse_staff_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.warehouse_serviceability ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sellers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.seller_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.seller_status_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.catalog_products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.product_variants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.seller_listings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.commission_rules ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inbound_shipments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inbound_shipment_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inventory_lots ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inventory_balances ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inventory_movements ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.carts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cart_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.order_status_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.stock_reservations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pick_tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pick_task_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shipments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shipment_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shipment_tracking_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.product_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.payment_webhook_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.return_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.return_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.refunds ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.seller_ledger_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.seller_payouts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.seller_payout_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.suppliers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.raw_materials ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.raw_material_purchases ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.raw_material_movements ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bom_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.production_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.production_material_consumptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sales_history_daily ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_model_artifacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.demand_forecasts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inventory_predictions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_catalog_generations ENABLE ROW LEVEL SECURITY;

-- ============================================================================
-- Public Read Policies (Geography, Storefront Catalog, Visible Reviews)
-- ============================================================================
CREATE POLICY "states_public_read" ON public.states
    FOR SELECT TO anon, authenticated USING (TRUE);

CREATE POLICY "districts_public_read" ON public.districts
    FOR SELECT TO anon, authenticated USING (is_active = TRUE OR public.current_user_has_role('admin'));

CREATE POLICY "pincodes_public_read" ON public.pincodes
    FOR SELECT TO anon, authenticated USING (TRUE);

CREATE POLICY "warehouse_serviceability_public_read" ON public.warehouse_serviceability
    FOR SELECT TO anon, authenticated USING (is_active = TRUE OR public.current_user_has_role('admin'));

CREATE POLICY "categories_public_read" ON public.categories
    FOR SELECT TO anon, authenticated USING (is_active = TRUE OR public.current_user_has_role('admin'));

CREATE POLICY "catalog_products_public_read" ON public.catalog_products
    FOR SELECT TO anon, authenticated USING (
        (moderation_status = 'approved' AND is_active = TRUE)
        OR public.current_user_has_role('admin')
        OR created_by = auth.uid()
    );

CREATE POLICY "product_variants_public_read" ON public.product_variants
    FOR SELECT TO anon, authenticated USING (
        (is_active = TRUE AND EXISTS (
            SELECT 1 FROM public.catalog_products cp
            WHERE cp.id = product_variants.catalog_product_id
              AND cp.moderation_status = 'approved'
              AND cp.is_active = TRUE
        ))
        OR public.current_user_has_role('admin')
    );

CREATE POLICY "seller_listings_public_read" ON public.seller_listings
    FOR SELECT TO anon, authenticated USING (
        (approval_status = 'approved' AND is_active = TRUE)
        OR seller_id = public.current_user_seller_id()
        OR public.current_user_has_role('admin')
    );

CREATE POLICY "product_reviews_public_read" ON public.product_reviews
    FOR SELECT TO anon, authenticated USING (
        is_visible = TRUE OR customer_id = auth.uid() OR public.current_user_has_role('admin')
    );

-- ============================================================================
-- Self-Owned User & Customer Policies
-- ============================================================================
CREATE POLICY "user_profiles_self_select" ON public.user_profiles
    FOR SELECT TO authenticated USING (id = auth.uid() OR public.current_user_has_role('admin'));

CREATE POLICY "user_profiles_self_update" ON public.user_profiles
    FOR UPDATE TO authenticated USING (id = auth.uid()) WITH CHECK (id = auth.uid());

CREATE POLICY "user_roles_self_select" ON public.user_roles
    FOR SELECT TO authenticated USING (user_id = auth.uid() OR public.current_user_has_role('admin'));

CREATE POLICY "user_addresses_self_all" ON public.user_addresses
    FOR ALL TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

CREATE POLICY "carts_self_all" ON public.carts
    FOR ALL TO authenticated
    USING (customer_id = auth.uid())
    WITH CHECK (customer_id = auth.uid());

CREATE POLICY "cart_items_self_all" ON public.cart_items
    FOR ALL TO authenticated
    USING (EXISTS (SELECT 1 FROM public.carts c WHERE c.id = cart_items.cart_id AND c.customer_id = auth.uid()))
    WITH CHECK (EXISTS (SELECT 1 FROM public.carts c WHERE c.id = cart_items.cart_id AND c.customer_id = auth.uid()));

CREATE POLICY "orders_customer_admin_select" ON public.orders
    FOR SELECT TO authenticated USING (customer_id = auth.uid() OR public.current_user_has_role('admin'));

CREATE POLICY "order_items_scoped_select" ON public.order_items
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id()
        OR public.current_user_has_role('admin')
        OR EXISTS (SELECT 1 FROM public.orders o WHERE o.id = order_items.order_id AND o.customer_id = auth.uid())
    );

CREATE POLICY "order_status_history_scoped_select" ON public.order_status_history
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR EXISTS (SELECT 1 FROM public.orders o WHERE o.id = order_status_history.order_id AND o.customer_id = auth.uid())
    );

CREATE POLICY "shipments_scoped_select" ON public.shipments
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR public.current_user_assigned_to_warehouse(warehouse_id)
        OR EXISTS (SELECT 1 FROM public.orders o WHERE o.id = shipments.order_id AND o.customer_id = auth.uid())
    );

CREATE POLICY "shipment_items_scoped_select" ON public.shipment_items
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR EXISTS (
            SELECT 1 FROM public.shipments s
            WHERE s.id = shipment_items.shipment_id
              AND (
                  public.current_user_assigned_to_warehouse(s.warehouse_id)
                  OR EXISTS (SELECT 1 FROM public.orders o WHERE o.id = s.order_id AND o.customer_id = auth.uid())
              )
        )
    );

CREATE POLICY "shipment_tracking_events_scoped_select" ON public.shipment_tracking_events
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR EXISTS (
            SELECT 1 FROM public.shipments s
            WHERE s.id = shipment_tracking_events.shipment_id
              AND (
                  public.current_user_assigned_to_warehouse(s.warehouse_id)
                  OR EXISTS (SELECT 1 FROM public.orders o WHERE o.id = s.order_id AND o.customer_id = auth.uid())
              )
        )
    );

CREATE POLICY "payments_scoped_select" ON public.payments
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR EXISTS (SELECT 1 FROM public.orders o WHERE o.id = payments.order_id AND o.customer_id = auth.uid())
    );

CREATE POLICY "return_requests_scoped_select" ON public.return_requests
    FOR SELECT TO authenticated USING (
        customer_id = auth.uid()
        OR public.current_user_has_role('admin')
        OR public.current_user_assigned_to_warehouse(warehouse_id)
    );

CREATE POLICY "return_items_scoped_select" ON public.return_items
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR EXISTS (
            SELECT 1 FROM public.return_requests rr
            WHERE rr.id = return_items.return_request_id
              AND (rr.customer_id = auth.uid() OR public.current_user_assigned_to_warehouse(rr.warehouse_id))
        )
    );

CREATE POLICY "refunds_scoped_select" ON public.refunds
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR EXISTS (SELECT 1 FROM public.orders o WHERE o.id = refunds.order_id AND o.customer_id = auth.uid())
    );

-- ============================================================================
-- Seller Isolation Policies (Strict seller_id ownership + Admin oversight)
-- ============================================================================
CREATE POLICY "sellers_owner_admin_select" ON public.sellers
    FOR SELECT TO authenticated USING (user_id = auth.uid() OR public.current_user_has_role('admin'));

CREATE POLICY "seller_documents_owner_admin_select" ON public.seller_documents
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "seller_status_history_owner_admin_select" ON public.seller_status_history
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "seller_ledger_owner_admin_select" ON public.seller_ledger_entries
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "seller_payouts_owner_admin_select" ON public.seller_payouts
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "seller_payout_items_owner_admin_select" ON public.seller_payout_items
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR EXISTS (
            SELECT 1 FROM public.seller_payouts sp
            WHERE sp.id = seller_payout_items.payout_id
              AND sp.seller_id = public.current_user_seller_id()
        )
    );

CREATE POLICY "suppliers_owner_admin_select" ON public.suppliers
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "raw_materials_owner_admin_select" ON public.raw_materials
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "raw_material_purchases_owner_admin_select" ON public.raw_material_purchases
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "raw_material_movements_owner_admin_select" ON public.raw_material_movements
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "bom_items_owner_admin_select" ON public.bom_items
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "production_orders_owner_admin_select" ON public.production_orders
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "production_material_consumptions_owner_admin_select" ON public.production_material_consumptions
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR EXISTS (
            SELECT 1 FROM public.production_orders po
            WHERE po.id = production_material_consumptions.production_order_id
              AND po.seller_id = public.current_user_seller_id()
        )
    );

CREATE POLICY "sales_history_daily_owner_admin_select" ON public.sales_history_daily
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "demand_forecasts_owner_admin_select" ON public.demand_forecasts
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "inventory_predictions_owner_admin_select" ON public.inventory_predictions
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

CREATE POLICY "ai_catalog_generations_owner_admin_select" ON public.ai_catalog_generations
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id() OR public.current_user_has_role('admin')
    );

-- ============================================================================
-- Warehouse & Inventory Policies (Assigned Warehouse Staff + Seller Own Stock + Admin)
-- ============================================================================
CREATE POLICY "warehouses_auth_select" ON public.warehouses
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR public.current_user_assigned_to_warehouse(id)
        OR is_active = TRUE
    );

CREATE POLICY "warehouse_zones_staff_admin_select" ON public.warehouse_zones
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin') OR public.current_user_assigned_to_warehouse(warehouse_id)
    );

CREATE POLICY "warehouse_bins_staff_admin_select" ON public.warehouse_bins
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin') OR public.current_user_assigned_to_warehouse(warehouse_id)
    );

CREATE POLICY "warehouse_staff_assignments_self_admin_select" ON public.warehouse_staff_assignments
    FOR SELECT TO authenticated USING (
        user_id = auth.uid() OR public.current_user_has_role('admin')
    );

CREATE POLICY "inbound_shipments_scoped_select" ON public.inbound_shipments
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id()
        OR public.current_user_assigned_to_warehouse(warehouse_id)
        OR public.current_user_has_role('admin')
    );

CREATE POLICY "inbound_shipment_items_scoped_select" ON public.inbound_shipment_items
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR EXISTS (
            SELECT 1 FROM public.inbound_shipments ins
            WHERE ins.id = inbound_shipment_items.inbound_shipment_id
              AND (
                  ins.seller_id = public.current_user_seller_id()
                  OR public.current_user_assigned_to_warehouse(ins.warehouse_id)
              )
        )
    );

CREATE POLICY "inventory_lots_scoped_select" ON public.inventory_lots
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id()
        OR public.current_user_assigned_to_warehouse(warehouse_id)
        OR public.current_user_has_role('admin')
    );

CREATE POLICY "inventory_balances_scoped_select" ON public.inventory_balances
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id()
        OR public.current_user_assigned_to_warehouse(warehouse_id)
        OR public.current_user_has_role('admin')
    );

CREATE POLICY "inventory_movements_scoped_select" ON public.inventory_movements
    FOR SELECT TO authenticated USING (
        seller_id = public.current_user_seller_id()
        OR public.current_user_assigned_to_warehouse(warehouse_id)
        OR public.current_user_has_role('admin')
    );

CREATE POLICY "stock_reservations_admin_staff_select" ON public.stock_reservations
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR EXISTS (
            SELECT 1 FROM public.orders o WHERE o.id = stock_reservations.order_id AND o.customer_id = auth.uid()
        )
        OR EXISTS (
            SELECT 1 FROM public.inventory_balances ib
            WHERE ib.id = stock_reservations.inventory_balance_id
              AND public.current_user_assigned_to_warehouse(ib.warehouse_id)
        )
    );

CREATE POLICY "pick_tasks_staff_admin_select" ON public.pick_tasks
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin') OR public.current_user_assigned_to_warehouse(warehouse_id)
    );

CREATE POLICY "pick_task_items_staff_admin_select" ON public.pick_task_items
    FOR SELECT TO authenticated USING (
        public.current_user_has_role('admin')
        OR EXISTS (
            SELECT 1 FROM public.pick_tasks pt
            WHERE pt.id = pick_task_items.pick_task_id
              AND public.current_user_assigned_to_warehouse(pt.warehouse_id)
        )
    );

-- ============================================================================
-- Admin-Only Governance Tables
-- ============================================================================
CREATE POLICY "commission_rules_admin_select" ON public.commission_rules
    FOR SELECT TO authenticated USING (public.current_user_has_role('admin'));

CREATE POLICY "payment_webhook_events_admin_select" ON public.payment_webhook_events
    FOR SELECT TO authenticated USING (public.current_user_has_role('admin'));

CREATE POLICY "ai_model_artifacts_admin_select" ON public.ai_model_artifacts
    FOR SELECT TO authenticated USING (public.current_user_has_role('admin'));

-- ============================================================================
-- Storage Buckets (product-images public; seller-documents, return-evidence, ai-models private)
-- ============================================================================
INSERT INTO storage.buckets (id, name, public)
VALUES
    ('product-images', 'product-images', TRUE),
    ('seller-documents', 'seller-documents', FALSE),
    ('return-evidence', 'return-evidence', FALSE),
    ('ai-models', 'ai-models', FALSE)
ON CONFLICT (id) DO UPDATE SET public = EXCLUDED.public;

CREATE POLICY "product_images_public_read" ON storage.objects
    FOR SELECT TO anon, authenticated
    USING (bucket_id = 'product-images');

CREATE POLICY "seller_documents_owner_or_admin_read" ON storage.objects
    FOR SELECT TO authenticated
    USING (
        bucket_id = 'seller-documents'
        AND (
            public.current_user_has_role('admin')
            OR (storage.foldername(name))[1] = public.current_user_seller_id()::TEXT
        )
    );

CREATE POLICY "return_evidence_owner_or_admin_read" ON storage.objects
    FOR SELECT TO authenticated
    USING (
        bucket_id = 'return-evidence'
        AND (
            public.current_user_has_role('admin')
            OR (storage.foldername(name))[1] = auth.uid()::TEXT
        )
    );
