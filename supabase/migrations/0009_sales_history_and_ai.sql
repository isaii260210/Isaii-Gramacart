-- Migration 0009: Sales History and Applied AI Predictions
-- Matches docs/database-schema.md (Domain 13)

-- 13.1 sales_history_daily
CREATE TABLE IF NOT EXISTS public.sales_history_daily (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sales_date DATE NOT NULL,
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    variant_id UUID NOT NULL REFERENCES public.product_variants(id) ON DELETE CASCADE,
    warehouse_id UUID REFERENCES public.warehouses(id) ON DELETE SET NULL,
    district_id UUID REFERENCES public.districts(id) ON DELETE SET NULL,
    units_sold INTEGER NOT NULL DEFAULT 0,
    gross_revenue NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    avg_selling_price NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    stockout_hours SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_sales_history_units CHECK (units_sold >= 0),
    CONSTRAINT chk_sales_history_revenue CHECK (gross_revenue >= 0),
    CONSTRAINT chk_sales_history_avg_price CHECK (avg_selling_price >= 0),
    CONSTRAINT chk_sales_history_stockout CHECK (stockout_hours BETWEEN 0 AND 24),
    CONSTRAINT uq_sales_history_daily UNIQUE NULLS NOT DISTINCT (
        sales_date, seller_id, variant_id, warehouse_id, district_id
    )
);

CREATE INDEX IF NOT EXISTS idx_sales_history_ml
    ON public.sales_history_daily(seller_id, variant_id, sales_date DESC);

CREATE TRIGGER trg_sales_history_daily_set_updated_at
    BEFORE UPDATE ON public.sales_history_daily
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- 13.2 ai_model_artifacts
CREATE TABLE IF NOT EXISTS public.ai_model_artifacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_name VARCHAR(80) NOT NULL,
    model_version VARCHAR(40) NOT NULL,
    algorithm VARCHAR(80) NOT NULL,
    storage_path TEXT NOT NULL,
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    trained_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_ai_model_name_version UNIQUE (model_name, model_version)
);

-- 13.3 demand_forecasts
CREATE TABLE IF NOT EXISTS public.demand_forecasts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    variant_id UUID NOT NULL REFERENCES public.product_variants(id) ON DELETE CASCADE,
    warehouse_id UUID REFERENCES public.warehouses(id) ON DELETE SET NULL,
    model_artifact_id UUID REFERENCES public.ai_model_artifacts(id) ON DELETE SET NULL,
    forecast_date DATE NOT NULL,
    horizon_days INTEGER NOT NULL,
    predicted_units NUMERIC(12, 2) NOT NULL,
    confidence_low NUMERIC(12, 2) NOT NULL,
    confidence_high NUMERIC(12, 2) NOT NULL,
    feature_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_demand_forecasts_horizon CHECK (horizon_days IN (7, 14, 30, 60, 90)),
    CONSTRAINT chk_demand_forecasts_units CHECK (predicted_units >= 0),
    CONSTRAINT chk_demand_forecasts_conf_low CHECK (confidence_low >= 0),
    CONSTRAINT chk_demand_forecasts_conf_high CHECK (confidence_high >= confidence_low)
);

CREATE INDEX IF NOT EXISTS idx_demand_forecasts_seller ON public.demand_forecasts(seller_id, forecast_date DESC);

-- 13.4 inventory_predictions
CREATE TABLE IF NOT EXISTS public.inventory_predictions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    variant_id UUID NOT NULL REFERENCES public.product_variants(id) ON DELETE CASCADE,
    warehouse_id UUID REFERENCES public.warehouses(id) ON DELETE SET NULL,
    model_artifact_id UUID REFERENCES public.ai_model_artifacts(id) ON DELETE SET NULL,
    prediction_date DATE NOT NULL,
    current_available_qty INTEGER NOT NULL,
    predicted_daily_demand NUMERIC(10, 2) NOT NULL,
    estimated_days_to_stockout NUMERIC(10, 2),
    stockout_risk_level VARCHAR(20) NOT NULL,
    recommended_restock_qty INTEGER NOT NULL,
    recommended_production_qty INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_inv_pred_avail CHECK (current_available_qty >= 0),
    CONSTRAINT chk_inv_pred_demand CHECK (predicted_daily_demand >= 0),
    CONSTRAINT chk_inv_pred_risk CHECK (stockout_risk_level IN ('low', 'medium', 'high', 'critical')),
    CONSTRAINT chk_inv_pred_restock CHECK (recommended_restock_qty >= 0),
    CONSTRAINT chk_inv_pred_prod CHECK (recommended_production_qty >= 0)
);

CREATE INDEX IF NOT EXISTS idx_inventory_predictions_seller ON public.inventory_predictions(seller_id, prediction_date DESC);

-- 13.5 ai_catalog_generations
CREATE TABLE IF NOT EXISTS public.ai_catalog_generations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES public.sellers(id) ON DELETE CASCADE,
    input_keywords TEXT NOT NULL,
    input_attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    suggested_category_id UUID REFERENCES public.categories(id) ON DELETE SET NULL,
    suggested_title VARCHAR(250) NOT NULL,
    suggested_description TEXT NOT NULL,
    suggested_hsn_code VARCHAR(8),
    suggested_attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    suggested_price_min NUMERIC(12, 2),
    suggested_price_max NUMERIC(12, 2),
    confidence_score NUMERIC(5, 4),
    linked_catalog_product_id UUID REFERENCES public.catalog_products(id) ON DELETE SET NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'draft',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_ai_cat_confidence CHECK (
        confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)
    ),
    CONSTRAINT chk_ai_cat_status CHECK (status IN ('draft', 'accepted', 'discarded'))
);

CREATE TRIGGER trg_ai_catalog_generations_set_updated_at
    BEFORE UPDATE ON public.ai_catalog_generations
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();
