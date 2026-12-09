-- Migration 0011: Phase 2B Security Remediation (Local Hardened Migration — NOT Yet Applied Remotely)
-- Preserves FastAPI-only business-write architecture and least-privilege RLS defense-in-depth.
-- Does not alter 0001-0010 migration files, execute GRANT/REVOKE, or enable FORCE ROW LEVEL SECURITY.
--
-- Transaction safety note:
--   All statements below are transactional PostgreSQL DDL (no CONCURRENTLY, VACUUM, or ALTER SYSTEM).
--   Matches 0001-0010 by omitting manual BEGIN;/COMMIT; so it stays compatible with `supabase db push`
--   and `supabase migration up` (where Supabase CLI wraps each file in an outer transaction).
--   Execute atomically via `supabase db push`, `psql --single-transaction`, or a full-file SQL Editor run;
--   do not run partial statement selections or bare `psql -f` without `--single-transaction`.

-- ============================================================================
-- 1. Enforce user_profiles.is_active = TRUE inside SECURITY DEFINER helper functions
--    Preserves exact signatures, parameter names, STABLE, SECURITY DEFINER,
--    SET search_path = public, auth.uid() binding, and postgres ownership/OIDs.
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
        JOIN public.user_profiles up ON up.id = ur.user_id
        WHERE ur.user_id = auth.uid()
          AND ur.role = target_role
          AND ur.is_active = TRUE
          AND up.is_active = TRUE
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
    JOIN public.user_profiles up ON up.id = s.user_id
    WHERE s.user_id = auth.uid()
      AND up.is_active = TRUE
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
        JOIN public.user_profiles up ON up.id = wsa.user_id
        JOIN public.user_roles ur ON ur.user_id = wsa.user_id
        WHERE wsa.user_id = auth.uid()
          AND wsa.warehouse_id = target_warehouse_id
          AND wsa.is_active = TRUE
          AND up.is_active = TRUE
          AND ur.role = 'warehouse_staff'
          AND ur.is_active = TRUE
    );
$$;

-- ============================================================================
-- 2. Remove direct authenticated UPDATE policy on user_profiles
--    Profile updates flow strictly through FastAPI PATCH /api/v1/users/me
--    so sensitive columns (email, is_active) cannot be modified via PostgREST.
-- ============================================================================
DROP POLICY IF EXISTS "user_profiles_self_update" ON public.user_profiles;

-- ============================================================================
-- 3. Replace broad FOR ALL policies with idempotent FOR SELECT policies on
--    user_addresses, carts, and cart_items.
--    Drops both legacy *_self_all and replacement *_self_select before CREATE
--    so reapplying migration 0011 succeeds idempotently.
-- ============================================================================
DROP POLICY IF EXISTS "user_addresses_self_all" ON public.user_addresses;
DROP POLICY IF EXISTS "user_addresses_self_select" ON public.user_addresses;
CREATE POLICY "user_addresses_self_select" ON public.user_addresses
    FOR SELECT TO authenticated
    USING (user_id = auth.uid());

DROP POLICY IF EXISTS "carts_self_all" ON public.carts;
DROP POLICY IF EXISTS "carts_self_select" ON public.carts;
CREATE POLICY "carts_self_select" ON public.carts
    FOR SELECT TO authenticated
    USING (customer_id = auth.uid());

DROP POLICY IF EXISTS "cart_items_self_all" ON public.cart_items;
DROP POLICY IF EXISTS "cart_items_self_select" ON public.cart_items;
CREATE POLICY "cart_items_self_select" ON public.cart_items
    FOR SELECT TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.carts c
            WHERE c.id = cart_items.cart_id
              AND c.customer_id = auth.uid()
        )
    );

-- ============================================================================
-- 4. Restrict warehouses read policy strictly to admin and assigned warehouse staff
--    Removes broad seller direct table access so internal address_line1,
--    contact_phone, and inactive warehouse rows are never exposed via PostgREST.
--    Seller hub selection will use a restricted FastAPI DTO (id, code, name, city)
--    for active hubs only when inbound ASN features are implemented.
--    Existing public geography lookups run server-side via ServiceabilityHubSchema.
-- ============================================================================
DROP POLICY IF EXISTS "warehouses_auth_select" ON public.warehouses;
DROP POLICY IF EXISTS "warehouses_scoped_select" ON public.warehouses;
CREATE POLICY "warehouses_scoped_select" ON public.warehouses
    FOR SELECT TO authenticated
    USING (
        public.current_user_has_role('admin')
        OR public.current_user_assigned_to_warehouse(id)
    );
