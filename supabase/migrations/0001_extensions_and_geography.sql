-- Migration 0001: PostgreSQL extensions, updated_at trigger helper, and Geography tables
-- Matches docs/database-schema.md (Domain 2: states, districts, pincodes)

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Reusable trigger function to automatically maintain updated_at timestamps
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

-- 2.1 states
CREATE TABLE IF NOT EXISTS public.states (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(10) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL UNIQUE,
    gst_state_code VARCHAR(2) NOT NULL UNIQUE,
    is_launch_active BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_states_set_updated_at
    BEFORE UPDATE ON public.states
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 2.2 districts
CREATE TABLE IF NOT EXISTS public.districts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    state_id UUID NOT NULL REFERENCES public.states(id) ON DELETE RESTRICT,
    name VARCHAR(100) NOT NULL,
    code VARCHAR(20),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_districts_state_name UNIQUE (state_id, name)
);

CREATE INDEX IF NOT EXISTS idx_districts_state_id ON public.districts(state_id);

CREATE TRIGGER trg_districts_set_updated_at
    BEFORE UPDATE ON public.districts
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 2.3 pincodes
CREATE TABLE IF NOT EXISTS public.pincodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code VARCHAR(6) NOT NULL UNIQUE,
    district_id UUID NOT NULL REFERENCES public.districts(id) ON DELETE RESTRICT,
    locality_name VARCHAR(150) NOT NULL,
    is_serviceable BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_pincodes_indian_format CHECK (code ~ '^[1-9][0-9]{5}$')
);

CREATE INDEX IF NOT EXISTS idx_pincodes_district_id ON public.pincodes(district_id);
CREATE INDEX IF NOT EXISTS idx_pincodes_serviceable ON public.pincodes(is_serviceable) WHERE is_serviceable = TRUE;

CREATE TRIGGER trg_pincodes_set_updated_at
    BEFORE UPDATE ON public.pincodes
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
