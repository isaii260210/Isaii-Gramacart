-- Migration 0007: Payments, Webhook Deduplication, Returns, Refunds & Seller Settlements
-- Matches docs/database-schema.md (Domain 9)

-- 9.1 payments
CREATE TABLE IF NOT EXISTS public.payments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES public.orders(id) ON DELETE RESTRICT,
    payment_provider VARCHAR(40) NOT NULL,
    provider_order_id VARCHAR(128),
    provider_payment_id VARCHAR(128) UNIQUE,
    idempotency_key VARCHAR(128) NOT NULL UNIQUE,
    amount NUMERIC(12, 2) NOT NULL,
    currency CHAR(3) NOT NULL DEFAULT 'INR',
    payment_method VARCHAR(40),
    status VARCHAR(30) NOT NULL DEFAULT 'initiated',
    failure_reason TEXT,
    paid_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_payments_provider CHECK (
        payment_provider IN ('razorpay', 'stripe', 'upi_mock', 'cod')
    ),
    CONSTRAINT chk_payments_amount CHECK (amount > 0),
    CONSTRAINT chk_payments_status CHECK (
        status IN ('initiated', 'pending', 'captured', 'failed', 'refunded')
    )
);

CREATE INDEX IF NOT EXISTS idx_payments_order_id ON public.payments(order_id);

CREATE TRIGGER trg_payments_set_updated_at
    BEFORE UPDATE ON public.payments
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 9.2 payment_webhook_events (deduplication table)
CREATE TABLE IF NOT EXISTS public.payment_webhook_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    provider VARCHAR(40) NOT NULL,
    provider_event_id VARCHAR(150) NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    processing_status VARCHAR(25) NOT NULL DEFAULT 'received',
    error_message TEXT,
    processed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_webhook_provider_event UNIQUE (provider, provider_event_id),
    CONSTRAINT chk_webhook_processing_status CHECK (
        processing_status IN ('received', 'processed', 'ignored', 'failed')
    )
);

-- 9.3 return_requests
CREATE TABLE IF NOT EXISTS public.return_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    return_number VARCHAR(40) NOT NULL UNIQUE,
    order_id UUID NOT NULL REFERENCES public.orders(id) ON DELETE RESTRICT,
    customer_id UUID NOT NULL REFERENCES public.user_profiles(id) ON DELETE RESTRICT,
    warehouse_id UUID NOT NULL REFERENCES public.warehouses(id) ON DELETE RESTRICT,
    reason_category VARCHAR(40) NOT NULL,
    customer_notes TEXT,
    evidence_image_paths JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(30) NOT NULL DEFAULT 'requested',
    reviewed_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    resolution_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_return_requests_reason CHECK (
        reason_category IN ('damaged', 'expired', 'wrong_item', 'quality_issue', 'missing_parts', 'other')
    ),
    CONSTRAINT chk_return_requests_status CHECK (
        status IN (
            'requested', 'approved', 'rejected', 'pickup_scheduled',
            'received_at_warehouse', 'inspected', 'refunded', 'closed'
        )
    )
);

CREATE INDEX IF NOT EXISTS idx_return_requests_customer ON public.return_requests(customer_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_return_requests_wh_status ON public.return_requests(warehouse_id, status);

CREATE TRIGGER trg_return_requests_set_updated_at
    BEFORE UPDATE ON public.return_requests
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 9.4 return_items
CREATE TABLE IF NOT EXISTS public.return_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    return_request_id UUID NOT NULL REFERENCES public.return_requests(id) ON DELETE CASCADE,
    order_item_id UUID NOT NULL REFERENCES public.order_items(id) ON DELETE RESTRICT,
    shipment_item_id UUID REFERENCES public.shipment_items(id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL,
    inspection_outcome VARCHAR(30),
    restocked_lot_id UUID REFERENCES public.inventory_lots(id) ON DELETE SET NULL,
    refund_amount NUMERIC(12, 2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_return_items_qty CHECK (quantity > 0),
    CONSTRAINT chk_return_items_outcome CHECK (
        inspection_outcome IS NULL OR inspection_outcome IN ('pending', 'restockable', 'damaged_writeoff', 'return_to_seller')
    ),
    CONSTRAINT chk_return_items_refund CHECK (refund_amount >= 0)
);

CREATE TRIGGER trg_return_items_set_updated_at
    BEFORE UPDATE ON public.return_items
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 9.5 refunds
CREATE TABLE IF NOT EXISTS public.refunds (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    return_request_id UUID REFERENCES public.return_requests(id) ON DELETE RESTRICT,
    order_id UUID NOT NULL REFERENCES public.orders(id) ON DELETE RESTRICT,
    payment_id UUID NOT NULL REFERENCES public.payments(id) ON DELETE RESTRICT,
    provider_refund_id VARCHAR(128) UNIQUE,
    amount NUMERIC(12, 2) NOT NULL,
    status VARCHAR(25) NOT NULL DEFAULT 'initiated',
    processed_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    processed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_refunds_amount CHECK (amount > 0),
    CONSTRAINT chk_refunds_status CHECK (status IN ('initiated', 'processing', 'succeeded', 'failed'))
);

CREATE TRIGGER trg_refunds_set_updated_at
    BEFORE UPDATE ON public.refunds
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 9.6 seller_ledger_entries
CREATE TABLE IF NOT EXISTS public.seller_ledger_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE RESTRICT,
    order_item_id UUID REFERENCES public.order_items(id) ON DELETE RESTRICT,
    return_item_id UUID REFERENCES public.return_items(id) ON DELETE RESTRICT,
    entry_type VARCHAR(30) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    balance_after NUMERIC(12, 2) NOT NULL,
    eligibility_status VARCHAR(25) NOT NULL DEFAULT 'held',
    eligible_at TIMESTAMPTZ,
    description TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_seller_ledger_type CHECK (
        entry_type IN (
            'sale_credit', 'commission_debit', 'return_clawback',
            'commission_reversal', 'shipping_recovery', 'payout_debit', 'manual_adjustment'
        )
    ),
    CONSTRAINT chk_seller_ledger_amount_nonzero CHECK (amount <> 0),
    CONSTRAINT chk_seller_ledger_eligibility CHECK (
        eligibility_status IN ('held', 'eligible', 'settled', 'reversed')
    )
);

CREATE INDEX IF NOT EXISTS idx_seller_ledger_eligible
    ON public.seller_ledger_entries(seller_id, eligibility_status, eligible_at);

-- 9.7 seller_payouts
CREATE TABLE IF NOT EXISTS public.seller_payouts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    payout_reference VARCHAR(50) NOT NULL UNIQUE,
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE RESTRICT,
    gross_sales_amount NUMERIC(12, 2) NOT NULL,
    commission_deducted NUMERIC(12, 2) NOT NULL,
    adjustments_amount NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    net_payout_amount NUMERIC(12, 2) NOT NULL,
    status VARCHAR(25) NOT NULL DEFAULT 'pending',
    bank_utr_number VARCHAR(64),
    initiated_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    paid_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_seller_payouts_gross CHECK (gross_sales_amount >= 0),
    CONSTRAINT chk_seller_payouts_comm CHECK (commission_deducted >= 0),
    CONSTRAINT chk_seller_payouts_net CHECK (net_payout_amount > 0),
    CONSTRAINT chk_seller_payouts_status CHECK (status IN ('pending', 'processing', 'completed', 'failed'))
);

CREATE INDEX IF NOT EXISTS idx_seller_payouts_seller ON public.seller_payouts(seller_id, created_at DESC);

CREATE TRIGGER trg_seller_payouts_set_updated_at
    BEFORE UPDATE ON public.seller_payouts
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 9.8 seller_payout_items
CREATE TABLE IF NOT EXISTS public.seller_payout_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    payout_id UUID NOT NULL REFERENCES public.seller_payouts(id) ON DELETE CASCADE,
    ledger_entry_id UUID NOT NULL UNIQUE REFERENCES public.seller_ledger_entries(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
