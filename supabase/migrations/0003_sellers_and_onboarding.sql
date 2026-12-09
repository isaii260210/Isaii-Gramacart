-- Migration 0003: Seller Onboarding, Private KYC Documents & Status History
-- Matches docs/database-schema.md (Domain 3: sellers, seller_documents, seller_status_history)

-- 3.1 sellers
CREATE TABLE IF NOT EXISTS public.sellers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES public.user_profiles(id) ON DELETE RESTRICT,
    business_name VARCHAR(200) NOT NULL,
    legal_name VARCHAR(200) NOT NULL,
    seller_type VARCHAR(40) NOT NULL,
    gstin VARCHAR(15) UNIQUE,
    pan_number VARCHAR(10) NOT NULL,
    udyam_registration_no VARCHAR(30),
    fssai_license_no VARCHAR(20),
    bank_account_holder VARCHAR(150) NOT NULL,
    bank_account_number_last4 VARCHAR(4) NOT NULL,
    bank_account_number_encrypted TEXT NOT NULL,
    bank_ifsc_code VARCHAR(11) NOT NULL,
    origin_address TEXT NOT NULL,
    origin_pincode_id UUID NOT NULL REFERENCES public.pincodes(id) ON DELETE RESTRICT,
    onboarding_status VARCHAR(30) NOT NULL DEFAULT 'draft',
    rejection_reason TEXT,
    approved_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_sellers_type CHECK (
        seller_type IN ('individual_artisan', 'fpo_cooperative', 'shg_collective', 'msme_manufacturer', 'wholesaler')
    ),
    CONSTRAINT chk_sellers_gstin CHECK (
        gstin IS NULL OR gstin ~ '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$'
    ),
    CONSTRAINT chk_sellers_pan CHECK (pan_number ~ '^[A-Z]{5}[0-9]{4}[A-Z]{1}$'),
    CONSTRAINT chk_sellers_ifsc CHECK (bank_ifsc_code ~ '^[A-Z]{4}0[A-Z0-9]{6}$'),
    CONSTRAINT chk_sellers_onboarding_status CHECK (
        onboarding_status IN ('draft', 'submitted', 'under_review', 'approved', 'rejected', 'suspended')
    )
);

CREATE INDEX IF NOT EXISTS idx_sellers_onboarding_status ON public.sellers(onboarding_status);

CREATE TRIGGER trg_sellers_set_updated_at
    BEFORE UPDATE ON public.sellers
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 3.2 seller_documents
CREATE TABLE IF NOT EXISTS public.seller_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    document_type VARCHAR(40) NOT NULL,
    storage_bucket VARCHAR(100) NOT NULL DEFAULT 'seller-documents',
    storage_path TEXT NOT NULL UNIQUE,
    original_filename VARCHAR(255) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    verification_status VARCHAR(20) NOT NULL DEFAULT 'pending',
    reviewer_notes TEXT,
    reviewed_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_seller_docs_type CHECK (
        document_type IN (
            'pan_card', 'gst_certificate', 'udyam_certificate', 'fssai_license',
            'bank_cancelled_cheque', 'aadhaar_masked', 'fpo_registration', 'other'
        )
    ),
    CONSTRAINT chk_seller_docs_size CHECK (file_size_bytes > 0),
    CONSTRAINT chk_seller_docs_verification CHECK (verification_status IN ('pending', 'verified', 'rejected'))
);

CREATE INDEX IF NOT EXISTS idx_seller_documents_seller_id ON public.seller_documents(seller_id);

CREATE TRIGGER trg_seller_documents_set_updated_at
    BEFORE UPDATE ON public.seller_documents
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 3.3 seller_status_history (append-only audit log)
CREATE TABLE IF NOT EXISTS public.seller_status_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    from_status VARCHAR(30),
    to_status VARCHAR(30) NOT NULL,
    reason TEXT,
    changed_by UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_seller_status_history_seller_id ON public.seller_status_history(seller_id, created_at DESC);
