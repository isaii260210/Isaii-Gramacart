# GramaKart — Relational Database Schema Specification

> **Authoritative Source Rule:** In Phase 2, SQL migration files in `supabase/migrations/` will serve as the single authoritative database definition. SQLAlchemy 2.x models in `backend/app/models/` must map 1:1 to every table, column, constraint, and index defined below.

---

## 1. Core Database Conventions & Mentor Explanations

| Convention | Rule in GramaKart | Why We Do This (Beginner Mentor Note) |
| :--- | :--- | :--- |
| **Primary Keys** | `UUID` (`DEFAULT gen_random_uuid()`) | Prevents guessable sequential IDs (`/orders/101`), avoids ID collisions, and aligns with Supabase `auth.users(id)`. |
| **Auth Identity Link** | `user_profiles.id` references `auth.users(id)` | Supabase Auth owns passwords/OTPs inside `auth.users`. Using the exact same UUID as `user_profiles.id` makes `auth.uid()` match profile ownership directly. |
| **Currency Values** | `NUMERIC(12, 2)` (INR `₹`) | Floating-point types (`FLOAT`) introduce rounding errors (`0.1 + 0.2 = 0.30000000000000004`). Exact fixed-decimal `NUMERIC` is mandatory for prices, GST, commissions, and payouts. |
| **Tax & Commission %** | `NUMERIC(5, 2)` | Supports rates from `0.00` to `100.00` cleanly (e.g., `5.00%`, `12.00%`, `18.00%` GST). |
| **ERP Quantities** | `NUMERIC(12, 3)` | Raw materials (`kg`, `liters`, `meters`) require fractional precision, whereas finished packaged marketplace SKUs use `INTEGER`. |
| **Status Values** | `VARCHAR` + `CHECK (col IN (...))` | Easier to evolve in PostgreSQL migrations than `CREATE TYPE ... AS ENUM` while keeping strict DB-level validation. |
| **Timestamps** | `TIMESTAMPTZ NOT NULL DEFAULT NOW()` | Always stores UTC with timezone awareness; frontend renders in Indian Standard Time (`Asia/Kolkata`). |
| **Immutable Ledgers** | `inventory_movements`, `raw_material_movements`, `seller_ledger_entries` | Financial and stock histories are append-only audit trails—never overwrite past history. |

---

## 2. Entity-Relationship Diagram (Mermaid)

```mermaid
erDiagram
    auth_users {
        uuid id PK
        varchar email
    }

    user_profiles {
        uuid id PK "FK to auth.users"
        varchar full_name
        varchar email UK
        varchar phone UK
        varchar preferred_language
        boolean is_active
    }

    user_roles {
        uuid id PK
        uuid user_id FK
        varchar role
        boolean is_active
    }

    warehouse_staff_assignments {
        uuid id PK
        uuid user_id FK
        uuid warehouse_id FK
        varchar staff_role
        boolean is_active
    }

    user_addresses {
        uuid id PK
        uuid user_id FK
        uuid pincode_id FK
        boolean is_default
    }

    states {
        uuid id PK
        varchar code UK
        varchar name UK
        varchar gst_state_code UK
        boolean is_launch_active
    }

    districts {
        uuid id PK
        uuid state_id FK
        varchar name
        boolean is_active
    }

    pincodes {
        uuid id PK
        varchar code UK
        uuid district_id FK
        boolean is_serviceable
    }

    warehouse_serviceability {
        uuid id PK
        uuid warehouse_id FK
        uuid district_id FK
        integer priority
        numeric base_shipping_fee
    }

    sellers {
        uuid id PK
        uuid user_id FK
        varchar business_name
        varchar seller_type
        varchar gstin UK
        varchar pan_number
        uuid origin_pincode_id FK
        varchar onboarding_status
    }

    seller_documents {
        uuid id PK
        uuid seller_id FK
        varchar document_type
        text storage_path UK
        varchar verification_status
    }

    seller_status_history {
        uuid id PK
        uuid seller_id FK
        varchar from_status
        varchar to_status
        uuid changed_by FK
    }

    categories {
        uuid id PK
        uuid parent_id FK
        varchar slug UK
        numeric default_gst_rate
        numeric default_commission_rate
    }

    catalog_products {
        uuid id PK
        uuid category_id FK
        varchar title
        varchar slug UK
        varchar hsn_code
        numeric gst_rate
        uuid origin_district_id FK
        varchar moderation_status
    }

    product_variants {
        uuid id PK
        uuid catalog_product_id FK
        varchar sku_code UK
        varchar variant_label
        varchar unit_of_measure
        numeric net_quantity
    }

    seller_listings {
        uuid id PK
        uuid seller_id FK
        uuid variant_id FK
        numeric mrp
        numeric selling_price
        varchar approval_status
        boolean is_active
    }

    commission_rules {
        uuid id PK
        uuid category_id FK
        uuid seller_id FK
        numeric commission_rate
        boolean is_active
    }

    warehouses {
        uuid id PK
        varchar code UK
        varchar name
        uuid pincode_id FK
        boolean is_active
    }

    warehouse_zones {
        uuid id PK
        uuid warehouse_id FK
        varchar code
        varchar zone_type
    }

    warehouse_bins {
        uuid id PK
        uuid warehouse_id FK
        uuid zone_id FK
        varchar bin_code
        boolean is_pickable
    }

    inbound_shipments {
        uuid id PK
        varchar asn_number UK
        uuid seller_id FK
        uuid warehouse_id FK
        varchar status
    }

    inbound_shipment_items {
        uuid id PK
        uuid inbound_shipment_id FK
        uuid variant_id FK
        uuid production_order_id FK
        integer expected_qty
        integer received_good_qty
    }

    inventory_lots {
        uuid id PK
        varchar lot_number UK
        uuid seller_id FK
        uuid variant_id FK
        uuid warehouse_id FK
        uuid inbound_shipment_item_id FK
        date expiry_date
        varchar qc_status
    }

    inventory_balances {
        uuid id PK
        uuid seller_id FK
        uuid variant_id FK
        uuid warehouse_id FK
        uuid bin_id FK
        uuid lot_id FK
        integer qty_on_hand
        integer qty_reserved
    }

    inventory_movements {
        uuid id PK
        uuid inventory_balance_id FK
        uuid seller_id FK
        uuid variant_id FK
        uuid warehouse_id FK
        uuid bin_id FK
        uuid lot_id FK
        varchar movement_type
        integer qty_on_hand_delta
        integer qty_reserved_delta
    }

    stock_reservations {
        uuid id PK
        uuid order_id FK
        uuid order_item_id FK
        uuid inventory_balance_id FK
        integer quantity
        varchar status
        timestamptz expires_at
    }

    carts {
        uuid id PK
        uuid customer_id FK
    }

    cart_items {
        uuid id PK
        uuid cart_id FK
        uuid listing_id FK
        integer quantity
    }

    orders {
        uuid id PK
        varchar order_number UK
        uuid customer_id FK
        varchar idempotency_key
        uuid delivery_pincode_id FK
        varchar status
        varchar payment_status
        numeric total_amount
    }

    order_items {
        uuid id PK
        uuid order_id FK
        uuid listing_id FK
        uuid variant_id FK
        uuid seller_id FK
        integer quantity
        numeric unit_price_snapshot
        numeric line_total
        numeric commission_amount
    }

    order_status_history {
        uuid id PK
        uuid order_id FK
        varchar from_status
        varchar to_status
    }

    product_reviews {
        uuid id PK
        uuid catalog_product_id FK
        uuid seller_id FK
        uuid order_item_id FK
        uuid customer_id FK
        smallint rating
    }

    pick_tasks {
        uuid id PK
        varchar task_number UK
        uuid order_id FK
        uuid warehouse_id FK
        uuid assigned_to FK
        varchar status
    }

    pick_task_items {
        uuid id PK
        uuid pick_task_id FK
        uuid order_item_id FK
        uuid stock_reservation_id FK
        uuid bin_id FK
        uuid lot_id FK
        integer qty_to_pick
        integer qty_picked
    }

    shipments {
        uuid id PK
        varchar shipment_number UK
        uuid order_id FK
        uuid warehouse_id FK
        uuid pick_task_id FK
        varchar status
        varchar awb_tracking_number
    }

    shipment_items {
        uuid id PK
        uuid shipment_id FK
        uuid order_item_id FK
        uuid lot_id FK
        integer quantity
    }

    shipment_tracking_events {
        uuid id PK
        uuid shipment_id FK
        varchar status
        timestamptz event_time
    }

    payments {
        uuid id PK
        uuid order_id FK
        varchar payment_provider
        varchar idempotency_key UK
        numeric amount
        varchar status
    }

    payment_webhook_events {
        uuid id PK
        varchar provider
        varchar provider_event_id
        varchar processing_status
    }

    return_requests {
        uuid id PK
        varchar return_number UK
        uuid order_id FK
        uuid customer_id FK
        uuid warehouse_id FK
        varchar status
    }

    return_items {
        uuid id PK
        uuid return_request_id FK
        uuid order_item_id FK
        uuid shipment_item_id FK
        integer quantity
        varchar inspection_outcome
        numeric refund_amount
    }

    refunds {
        uuid id PK
        uuid return_request_id FK
        uuid order_id FK
        uuid payment_id FK
        numeric amount
        varchar status
    }

    seller_ledger_entries {
        uuid id PK
        uuid seller_id FK
        uuid order_item_id FK
        uuid return_item_id FK
        varchar entry_type
        numeric amount
        varchar eligibility_status
    }

    seller_payouts {
        uuid id PK
        varchar payout_reference UK
        uuid seller_id FK
        numeric net_payout_amount
        varchar status
    }

    seller_payout_items {
        uuid id PK
        uuid payout_id FK
        uuid ledger_entry_id FK
    }

    suppliers {
        uuid id PK
        uuid seller_id FK
        varchar name
        uuid district_id FK
    }

    raw_materials {
        uuid id PK
        uuid seller_id FK
        uuid primary_supplier_id FK
        varchar material_code
        numeric qty_on_hand
    }

    raw_material_purchases {
        uuid id PK
        uuid seller_id FK
        uuid supplier_id FK
        uuid raw_material_id FK
        numeric quantity
        numeric total_cost
    }

    raw_material_movements {
        uuid id PK
        uuid seller_id FK
        uuid raw_material_id FK
        varchar movement_type
        numeric quantity_delta
    }

    bom_items {
        uuid id PK
        uuid seller_id FK
        uuid variant_id FK
        uuid raw_material_id FK
        numeric qty_per_unit
    }

    production_orders {
        uuid id PK
        varchar production_number UK
        uuid seller_id FK
        uuid variant_id FK
        uuid target_warehouse_id FK
        integer planned_qty
        varchar status
    }

    production_material_consumptions {
        uuid id PK
        uuid production_order_id FK
        uuid raw_material_id FK
        numeric planned_qty
        numeric actual_consumed_qty
    }

    sales_history_daily {
        uuid id PK
        date sales_date
        uuid seller_id FK
        uuid variant_id FK
        uuid warehouse_id FK
        uuid district_id FK
        integer units_sold
    }

    ai_model_artifacts {
        uuid id PK
        varchar model_name
        varchar model_version
        boolean is_active
    }

    demand_forecasts {
        uuid id PK
        uuid seller_id FK
        uuid variant_id FK
        uuid warehouse_id FK
        uuid model_artifact_id FK
        integer horizon_days
        numeric predicted_units
    }

    inventory_predictions {
        uuid id PK
        uuid seller_id FK
        uuid variant_id FK
        uuid warehouse_id FK
        uuid model_artifact_id FK
        varchar stockout_risk_level
        integer recommended_restock_qty
    }

    ai_catalog_generations {
        uuid id PK
        uuid seller_id FK
        uuid suggested_category_id FK
        uuid linked_catalog_product_id FK
        varchar status
    }

    auth_users ||--|| user_profiles : "identifies"
    user_profiles ||--o{ user_roles : "holds"
    user_profiles ||--o{ warehouse_staff_assignments : "assigned_to"
    user_profiles ||--o{ user_addresses : "saves"
    user_profiles ||--o| sellers : "owns"
    user_profiles ||--o| carts : "owns"
    user_profiles ||--o{ orders : "places"

    states ||--o{ districts : "contains"
    districts ||--o{ pincodes : "contains"
    pincodes ||--o{ user_addresses : "locates"
    pincodes ||--o{ warehouses : "locates"
    pincodes ||--o{ sellers : "origin_of"
    warehouses ||--o{ warehouse_serviceability : "serves"
    districts ||--o{ warehouse_serviceability : "served_by"
    warehouses ||--o{ warehouse_staff_assignments : "employs"

    sellers ||--o{ seller_documents : "submits"
    sellers ||--o{ seller_status_history : "logs"
    sellers ||--o{ seller_listings : "publishes"
    sellers ||--o{ commission_rules : "overrides"

    categories ||--o{ categories : "parent_of"
    categories ||--o{ catalog_products : "classifies"
    categories ||--o{ commission_rules : "configures"
    districts ||--o{ catalog_products : "origin_of"
    catalog_products ||--o{ product_variants : "has"
    catalog_products ||--o{ product_reviews : "receives"
    product_variants ||--o{ seller_listings : "offered_via"

    warehouses ||--o{ warehouse_zones : "divided_into"
    warehouse_zones ||--o{ warehouse_bins : "contains"
    sellers ||--o{ inbound_shipments : "sends"
    warehouses ||--o{ inbound_shipments : "receives"
    inbound_shipments ||--o{ inbound_shipment_items : "lists"
    product_variants ||--o{ inbound_shipment_items : "received_as"
    inbound_shipment_items ||--o{ inventory_lots : "creates"
    sellers ||--o{ inventory_lots : "owns"
    product_variants ||--o{ inventory_lots : "tracked_in"
    warehouses ||--o{ inventory_lots : "stored_in"

    sellers ||--o{ inventory_balances : "owns"
    product_variants ||--o{ inventory_balances : "stocked_as"
    warehouses ||--o{ inventory_balances : "holds"
    warehouse_bins ||--o{ inventory_balances : "stores"
    inventory_lots ||--o{ inventory_balances : "quantified_in"
    inventory_balances ||--o{ inventory_movements : "audited_by"
    inventory_balances ||--o{ stock_reservations : "reserves"

    carts ||--o{ cart_items : "contains"
    seller_listings ||--o{ cart_items : "added_to"
    orders ||--o{ order_items : "contains"
    orders ||--o{ order_status_history : "logs"
    seller_listings ||--o{ order_items : "sold_as"
    order_items ||--o{ stock_reservations : "backed_by"
    order_items ||--o| product_reviews : "reviewed_via"

    orders ||--o{ pick_tasks : "picked_via"
    warehouses ||--o{ pick_tasks : "executes"
    pick_tasks ||--o{ pick_task_items : "lines"
    stock_reservations ||--|| pick_task_items : "allocates"
    orders ||--o{ shipments : "fulfilled_by"
    warehouses ||--o{ shipments : "dispatches"
    pick_tasks ||--o{ shipments : "packs_into"
    shipments ||--o{ shipment_items : "contains"
    order_items ||--o{ shipment_items : "shipped_in"
    inventory_lots ||--o{ shipment_items : "traced_from"
    shipments ||--o{ shipment_tracking_events : "tracks"

    orders ||--o{ payments : "paid_by"
    orders ||--o{ return_requests : "may_have"
    return_requests ||--o{ return_items : "lists"
    order_items ||--o{ return_items : "returned_via"
    return_requests ||--o{ refunds : "triggers"
    payments ||--o{ refunds : "refunded_via"

    sellers ||--o{ seller_ledger_entries : "earns"
    order_items ||--o{ seller_ledger_entries : "credits"
    return_items ||--o{ seller_ledger_entries : "claws_back"
    sellers ||--o{ seller_payouts : "receives"
    seller_payouts ||--o{ seller_payout_items : "bundles"
    seller_ledger_entries ||--|| seller_payout_items : "settled_by"

    sellers ||--o{ suppliers : "buys_from"
    sellers ||--o{ raw_materials : "stocks"
    suppliers ||--o{ raw_material_purchases : "supplies"
    raw_materials ||--o{ raw_material_purchases : "procured_via"
    raw_materials ||--o{ raw_material_movements : "audited_by"
    sellers ||--o{ bom_items : "defines"
    product_variants ||--o{ bom_items : "built_from"
    raw_materials ||--o{ bom_items : "ingredient_of"
    sellers ||--o{ production_orders : "manufactures"
    product_variants ||--o{ production_orders : "produces"
    production_orders ||--o{ production_material_consumptions : "consumes"
    production_orders ||--o{ inbound_shipment_items : "ships_to_wh"

    sellers ||--o{ sales_history_daily : "aggregates"
    product_variants ||--o{ sales_history_daily : "measures"
    ai_model_artifacts ||--o{ demand_forecasts : "generates"
    ai_model_artifacts ||--o{ inventory_predictions : "generates"
    sellers ||--o{ demand_forecasts : "receives"
    sellers ||--o{ inventory_predictions : "receives"
    sellers ||--o{ ai_catalog_generations : "drafts"
```

---

## 3. Detailed Table Specifications (56 Tables Across 13 Domains)

### Domain 1: Users & Roles

#### 1.1 `user_profiles`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL` | `PK`, `FK -> auth.users(id) ON DELETE CASCADE` | Matches Supabase Auth UUID directly |
| `full_name` | `VARCHAR(150)` | `NOT NULL` | | Display name |
| `email` | `VARCHAR(255)` | `NOT NULL` | `UNIQUE` | Mirrors auth email |
| `phone` | `VARCHAR(20)` | `NULL` | `UNIQUE` | Indian mobile number (`+91...`) |
| `preferred_language` | `VARCHAR(10)` | `NOT NULL DEFAULT 'en'` | `CHECK (preferred_language IN ('en', 'ta', 'hi'))` | Supports Tamil & pan-India localization |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | Soft-disable account without deleting history |
| `avatar_storage_path` | `TEXT` | `NULL` | | Optional profile avatar path |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | Auto-updated via trigger |

#### 1.2 `user_roles`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `user_id` | `UUID` | `NOT NULL` | `FK -> user_profiles(id) ON DELETE CASCADE` | |
| `role` | `VARCHAR(30)` | `NOT NULL` | `CHECK (role IN ('customer', 'seller', 'admin', 'warehouse_staff'))` | |
| `assigned_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | Admin who granted elevated role |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | `UNIQUE (user_id, role)` |

#### 1.3 `warehouse_staff_assignments`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `user_id` | `UUID` | `NOT NULL` | `FK -> user_profiles(id) ON DELETE CASCADE` | Must also hold `warehouse_staff` role |
| `warehouse_id` | `UUID` | `NOT NULL` | `FK -> warehouses(id) ON DELETE CASCADE` | Limits staff access to assigned warehouse |
| `staff_role` | `VARCHAR(30)` | `NOT NULL DEFAULT 'operator'` | `CHECK (staff_role IN ('manager', 'receiver', 'picker', 'packer', 'operator'))` | |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | `UNIQUE (user_id, warehouse_id)` |

#### 1.4 `user_addresses`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `user_id` | `UUID` | `NOT NULL` | `FK -> user_profiles(id) ON DELETE CASCADE` | |
| `label` | `VARCHAR(50)` | `NOT NULL DEFAULT 'Home'` | | e.g., Home, Farm, Office |
| `recipient_name` | `VARCHAR(150)` | `NOT NULL` | | |
| `recipient_phone` | `VARCHAR(20)` | `NOT NULL` | | |
| `address_line1` | `VARCHAR(255)` | `NOT NULL` | | |
| `address_line2` | `VARCHAR(255)` | `NULL` | | |
| `landmark` | `VARCHAR(150)` | `NULL` | | |
| `city_or_village` | `VARCHAR(120)` | `NOT NULL` | | |
| `pincode_id` | `UUID` | `NOT NULL` | `FK -> pincodes(id) ON DELETE RESTRICT` | Ties address to serviceable geography |
| `is_default` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | | Partial unique index per user where `is_default = TRUE` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

---

### Domain 2: Geography (Tamil Nadu Launch & Pan-India Scale)

#### 2.1 `states`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `code` | `VARCHAR(10)` | `NOT NULL` | `UNIQUE` | e.g., `TN`, `KA`, `KL` |
| `name` | `VARCHAR(100)` | `NOT NULL` | `UNIQUE` | e.g., `Tamil Nadu` |
| `gst_state_code` | `VARCHAR(2)` | `NOT NULL` | `UNIQUE` | e.g., `33` for Tamil Nadu |
| `is_launch_active` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | | Only `TN` active at launch; toggle to expand |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 2.2 `districts`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `state_id` | `UUID` | `NOT NULL` | `FK -> states(id) ON DELETE RESTRICT` | |
| `name` | `VARCHAR(100)` | `NOT NULL` | | e.g., `Madurai`, `Erode`, `Coimbatore` |
| `code` | `VARCHAR(20)` | `NULL` | | Optional district code |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | `UNIQUE (state_id, name)` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 2.3 `pincodes`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `code` | `VARCHAR(6)` | `NOT NULL` | `UNIQUE`, `CHECK (code ~ '^[1-9][0-9]{5}$')` | Valid 6-digit Indian PIN code |
| `district_id` | `UUID` | `NOT NULL` | `FK -> districts(id) ON DELETE RESTRICT` | |
| `locality_name` | `VARCHAR(150)` | `NOT NULL` | | Post office / taluk / area name |
| `is_serviceable` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 2.4 `warehouse_serviceability`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `warehouse_id` | `UUID` | `NOT NULL` | `FK -> warehouses(id) ON DELETE CASCADE` | |
| `district_id` | `UUID` | `NOT NULL` | `FK -> districts(id) ON DELETE CASCADE` | |
| `priority` | `INTEGER` | `NOT NULL DEFAULT 1` | `CHECK (priority >= 1)` | `1` = primary hub for district |
| `estimated_delivery_days` | `INTEGER` | `NOT NULL DEFAULT 2` | `CHECK (estimated_delivery_days >= 1)` | Customer SLA badge |
| `base_shipping_fee` | `NUMERIC(12, 2)` | `NOT NULL DEFAULT 0.00` | `CHECK (base_shipping_fee >= 0)` | INR shipping baseline |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | `UNIQUE (warehouse_id, district_id)` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

---

### Domain 3: Seller Onboarding

#### 3.1 `sellers`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `user_id` | `UUID` | `NOT NULL` | `UNIQUE`, `FK -> user_profiles(id) ON DELETE RESTRICT` | One seller business profile per auth user |
| `business_name` | `VARCHAR(200)` | `NOT NULL` | | Public store/brand name |
| `legal_name` | `VARCHAR(200)` | `NOT NULL` | | Registered entity/proprietor name |
| `seller_type` | `VARCHAR(40)` | `NOT NULL` | `CHECK (seller_type IN ('individual_artisan', 'fpo_cooperative', 'shg_collective', 'msme_manufacturer', 'wholesaler'))` | Tailored to rural Indian producers |
| `gstin` | `VARCHAR(15)` | `NULL` | `UNIQUE`, `CHECK (gstin IS NULL OR gstin ~ '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$')` | Optional below GST threshold |
| `pan_number` | `VARCHAR(10)` | `NOT NULL` | `CHECK (pan_number ~ '^[A-Z]{5}[0-9]{4}[A-Z]{1}$')` | Mandatory PAN |
| `udyam_registration_no` | `VARCHAR(30)` | `NULL` | | MSME Udyam registration |
| `fssai_license_no` | `VARCHAR(20)` | `NULL` | | Required for food/agro items |
| `bank_account_holder` | `VARCHAR(150)` | `NOT NULL` | | |
| `bank_account_number_last4` | `VARCHAR(4)` | `NOT NULL` | | Safe display suffix |
| `bank_account_number_encrypted` | `TEXT` | `NOT NULL` | | Encrypted at rest by backend |
| `bank_ifsc_code` | `VARCHAR(11)` | `NOT NULL` | `CHECK (bank_ifsc_code ~ '^[A-Z]{4}0[A-Z0-9]{6}$')` | Indian bank IFSC |
| `origin_address` | `TEXT` | `NOT NULL` | | Workshop / farm origin |
| `origin_pincode_id` | `UUID` | `NOT NULL` | `FK -> pincodes(id) ON DELETE RESTRICT` | |
| `onboarding_status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'draft'` | `CHECK (onboarding_status IN ('draft', 'submitted', 'under_review', 'approved', 'rejected', 'suspended'))` | |
| `rejection_reason` | `TEXT` | `NULL` | | Populated by Admin on rejection |
| `approved_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `approved_at` | `TIMESTAMPTZ` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 3.2 `seller_documents`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | |
| `document_type` | `VARCHAR(40)` | `NOT NULL` | `CHECK (document_type IN ('pan_card', 'gst_certificate', 'udyam_certificate', 'fssai_license', 'bank_cancelled_cheque', 'aadhaar_masked', 'fpo_registration', 'other'))` | |
| `storage_bucket` | `VARCHAR(100)` | `NOT NULL DEFAULT 'seller-documents'` | | Always private bucket |
| `storage_path` | `TEXT` | `NOT NULL` | `UNIQUE` | e.g., `<seller_id>/<uuid>.pdf` |
| `original_filename` | `VARCHAR(255)` | `NOT NULL` | | |
| `mime_type` | `VARCHAR(100)` | `NOT NULL` | | |
| `file_size_bytes` | `INTEGER` | `NOT NULL` | `CHECK (file_size_bytes > 0)` | |
| `verification_status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'pending'` | `CHECK (verification_status IN ('pending', 'verified', 'rejected'))` | |
| `reviewer_notes` | `TEXT` | `NULL` | | |
| `reviewed_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `reviewed_at` | `TIMESTAMPTZ` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 3.3 `seller_status_history`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | |
| `from_status` | `VARCHAR(30)` | `NULL` | | |
| `to_status` | `VARCHAR(30)` | `NOT NULL` | | |
| `reason` | `TEXT` | `NULL` | | |
| `changed_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | Append-only audit log |

---

### Domain 4: Categories & Catalog Products

#### 4.1 `categories`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `parent_id` | `UUID` | `NULL` | `FK -> categories(id) ON DELETE SET NULL` | Supports nested category trees |
| `name` | `VARCHAR(120)` | `NOT NULL` | | e.g., Spices & Condiments, Handloom |
| `slug` | `VARCHAR(140)` | `NOT NULL` | `UNIQUE` | |
| `description` | `TEXT` | `NULL` | | |
| `default_gst_rate` | `NUMERIC(5, 2)` | `NOT NULL DEFAULT 5.00` | `CHECK (default_gst_rate >= 0 AND default_gst_rate <= 28)` | |
| `default_commission_rate` | `NUMERIC(5, 2)` | `NOT NULL DEFAULT 10.00` | `CHECK (default_commission_rate >= 0 AND default_commission_rate <= 50)` | |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 4.2 `catalog_products` (Canonical Shared Catalog — Never Duplicated Per Seller)
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `category_id` | `UUID` | `NOT NULL` | `FK -> categories(id) ON DELETE RESTRICT` | |
| `title` | `VARCHAR(250)` | `NOT NULL` | | Canonical product name |
| `slug` | `VARCHAR(270)` | `NOT NULL` | `UNIQUE` | |
| `brand_or_gi_tag` | `VARCHAR(120)` | `NULL` | | e.g., `Erode Turmeric GI`, `Madurai Sungudi` |
| `description` | `TEXT` | `NOT NULL` | | |
| `hsn_code` | `VARCHAR(8)` | `NOT NULL` | | GST HSN classification |
| `gst_rate` | `NUMERIC(5, 2)` | `NOT NULL` | `CHECK (gst_rate >= 0 AND gst_rate <= 28)` | |
| `origin_district_id` | `UUID` | `NULL` | `FK -> districts(id) ON DELETE SET NULL` | Enables regional discovery filter |
| `attributes` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | | Shared specs (organic, shelf life, material) |
| `primary_image_path` | `TEXT` | `NULL` | | Public `product-images` path |
| `gallery_image_paths` | `JSONB` | `NOT NULL DEFAULT '[]'::jsonb` | | |
| `moderation_status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'pending'` | `CHECK (moderation_status IN ('pending', 'approved', 'rejected', 'archived'))` | Must be `approved` to appear in storefront |
| `moderation_notes` | `TEXT` | `NULL` | | |
| `created_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | Seller proposer or Admin |
| `approved_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `approved_at` | `TIMESTAMPTZ` | `NULL` | | |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 4.3 `product_reviews`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `catalog_product_id` | `UUID` | `NOT NULL` | `FK -> catalog_products(id) ON DELETE CASCADE` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | Tracks which seller fulfilled the reviewed purchase |
| `order_item_id` | `UUID` | `NOT NULL` | `UNIQUE`, `FK -> order_items(id) ON DELETE RESTRICT` | Verified purchase guarantee (1 review/item) |
| `customer_id` | `UUID` | `NOT NULL` | `FK -> user_profiles(id) ON DELETE CASCADE` | |
| `rating` | `SMALLINT` | `NOT NULL` | `CHECK (rating BETWEEN 1 AND 5)` | |
| `title` | `VARCHAR(150)` | `NULL` | | |
| `comment` | `TEXT` | `NULL` | | |
| `is_visible` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | Admin moderation flag |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

---

### Domain 5: Product Variants, Seller Listings & Commissions

#### 5.1 `product_variants`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `catalog_product_id` | `UUID` | `NOT NULL` | `FK -> catalog_products(id) ON DELETE CASCADE` | |
| `sku_code` | `VARCHAR(64)` | `NOT NULL` | `UNIQUE` | Canonical platform SKU |
| `variant_label` | `VARCHAR(120)` | `NOT NULL` | | e.g., `500g Glass Jar`, `6.2m Saree` |
| `unit_of_measure` | `VARCHAR(20)` | `NOT NULL` | `CHECK (unit_of_measure IN ('g', 'kg', 'ml', 'l', 'piece', 'pack', 'set', 'meter'))` | |
| `net_quantity` | `NUMERIC(10, 3)` | `NOT NULL` | `CHECK (net_quantity > 0)` | |
| `gross_weight_grams` | `INTEGER` | `NOT NULL` | `CHECK (gross_weight_grams > 0)` | Packed shipping weight |
| `barcode_ean` | `VARCHAR(32)` | `NULL` | | Optional EAN/UPC |
| `variant_attributes` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | | e.g., `{"color": "Maroon", "weave": "Korvai"}` |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | `UNIQUE (catalog_product_id, variant_label)` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 5.2 `seller_listings` (Multi-Seller Offers on Shared Variants)
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | |
| `variant_id` | `UUID` | `NOT NULL` | `FK -> product_variants(id) ON DELETE RESTRICT` | Multiple sellers point to same `variant_id` |
| `seller_sku` | `VARCHAR(64)` | `NULL` | | Seller's internal reference code |
| `mrp` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (mrp > 0)` | Maximum Retail Price (Indian legal metrological norm) |
| `selling_price` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (selling_price > 0 AND selling_price <= mrp)` | Seller's offer price |
| `min_order_qty` | `INTEGER` | `NOT NULL DEFAULT 1` | `CHECK (min_order_qty >= 1)` | |
| `max_order_qty` | `INTEGER` | `NOT NULL DEFAULT 50` | `CHECK (max_order_qty >= min_order_qty)` | |
| `approval_status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'pending'` | `CHECK (approval_status IN ('pending', 'approved', 'rejected', 'suspended'))` | |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | Seller toggle to pause listing |
| `rejection_reason` | `TEXT` | `NULL` | | |
| `approved_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `approved_at` | `TIMESTAMPTZ` | `NULL` | | `UNIQUE (seller_id, variant_id)` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 5.3 `commission_rules`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `category_id` | `UUID` | `NULL` | `FK -> categories(id) ON DELETE CASCADE` | `NULL` = applies across categories |
| `seller_id` | `UUID` | `NULL` | `FK -> sellers(id) ON DELETE CASCADE` | `NULL` = applies across sellers |
| `commission_rate` | `NUMERIC(5, 2)` | `NOT NULL` | `CHECK (commission_rate >= 0 AND commission_rate <= 50)` | |
| `effective_from` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `effective_to` | `TIMESTAMPTZ` | `NULL` | `CHECK (effective_to IS NULL OR effective_to > effective_from)` | |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | |
| `created_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

---

### Domain 6: Warehouses & Inventory (Strict Seller + Lot + Bin Isolation)

#### 6.1 `warehouses`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `code` | `VARCHAR(20)` | `NOT NULL` | `UNIQUE` | e.g., `TN-MDU-01`, `TN-CBE-01`, `TN-CHN-01` |
| `name` | `VARCHAR(150)` | `NOT NULL` | | |
| `address_line1` | `VARCHAR(255)` | `NOT NULL` | | |
| `city` | `VARCHAR(100)` | `NOT NULL` | | |
| `pincode_id` | `UUID` | `NOT NULL` | `FK -> pincodes(id) ON DELETE RESTRICT` | |
| `contact_phone` | `VARCHAR(20)` | `NULL` | | |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 6.2 `warehouse_zones`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `warehouse_id` | `UUID` | `NOT NULL` | `FK -> warehouses(id) ON DELETE CASCADE` | |
| `code` | `VARCHAR(20)` | `NOT NULL` | | e.g., `RCV-01`, `AMB-A`, `QRN-01` |
| `name` | `VARCHAR(100)` | `NOT NULL` | | |
| `zone_type` | `VARCHAR(30)` | `NOT NULL` | `CHECK (zone_type IN ('receiving', 'storage', 'cold_storage', 'quarantine', 'packing', 'dispatch'))` | |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | `UNIQUE (warehouse_id, code)` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 6.3 `warehouse_bins`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | `UNIQUE (id, warehouse_id)` enables composite FK safety |
| `warehouse_id` | `UUID` | `NOT NULL` | `FK -> warehouses(id) ON DELETE CASCADE` | |
| `zone_id` | `UUID` | `NOT NULL` | `FK -> warehouse_zones(id) ON DELETE CASCADE` | |
| `bin_code` | `VARCHAR(40)` | `NOT NULL` | | e.g., `A-01-R2-B3` |
| `is_pickable` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | `FALSE` for receiving/quarantine bins |
| `max_weight_kg` | `NUMERIC(10, 2)` | `NULL` | `CHECK (max_weight_kg IS NULL OR max_weight_kg > 0)` | |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | `UNIQUE (warehouse_id, bin_code)` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 6.4 `inbound_shipments`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | Seller Advance Shipment Notice (ASN) |
| `asn_number` | `VARCHAR(40)` | `NOT NULL` | `UNIQUE` | e.g., `ASN-20261206-0041` |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE RESTRICT` | |
| `warehouse_id` | `UUID` | `NOT NULL` | `FK -> warehouses(id) ON DELETE RESTRICT` | Destination hub |
| `status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'draft'` | `CHECK (status IN ('draft', 'submitted', 'in_transit', 'arrived', 'inspecting', 'received_partial', 'received_complete', 'cancelled'))` | |
| `carrier_name` | `VARCHAR(100)` | `NULL` | | |
| `tracking_reference` | `VARCHAR(100)` | `NULL` | | |
| `expected_arrival_date` | `DATE` | `NULL` | | |
| `arrived_at` | `TIMESTAMPTZ` | `NULL` | | |
| `received_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | Warehouse staff |
| `notes` | `TEXT` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 6.5 `inbound_shipment_items`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `inbound_shipment_id` | `UUID` | `NOT NULL` | `FK -> inbound_shipments(id) ON DELETE CASCADE` | |
| `variant_id` | `UUID` | `NOT NULL` | `FK -> product_variants(id) ON DELETE RESTRICT` | |
| `production_order_id` | `UUID` | `NULL` | `FK -> production_orders(id) ON DELETE SET NULL` | Links ERP batch to warehouse inward |
| `seller_batch_code` | `VARCHAR(64)` | `NULL` | | Seller lot/batch label |
| `expiry_date` | `DATE` | `NULL` | | Mandatory for perishables/food |
| `expected_qty` | `INTEGER` | `NOT NULL` | `CHECK (expected_qty > 0)` | |
| `received_good_qty` | `INTEGER` | `NOT NULL DEFAULT 0` | `CHECK (received_good_qty >= 0)` | |
| `received_damaged_qty` | `INTEGER` | `NOT NULL DEFAULT 0` | `CHECK (received_damaged_qty >= 0)` | |
| `inspection_notes` | `TEXT` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 6.6 `inventory_lots`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | `UNIQUE (id, seller_id, variant_id, warehouse_id)` for composite FK integrity |
| `lot_number` | `VARCHAR(64)` | `NOT NULL` | `UNIQUE` | System-generated traceable lot ID |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE RESTRICT` | Strict seller ownership |
| `variant_id` | `UUID` | `NOT NULL` | `FK -> product_variants(id) ON DELETE RESTRICT` | |
| `warehouse_id` | `UUID` | `NOT NULL` | `FK -> warehouses(id) ON DELETE RESTRICT` | |
| `inbound_shipment_item_id` | `UUID` | `NULL` | `FK -> inbound_shipment_items(id) ON DELETE SET NULL` | |
| `manufactured_date` | `DATE` | `NULL` | | |
| `expiry_date` | `DATE` | `NULL` | | Used for FEFO picking |
| `qc_status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'passed'` | `CHECK (qc_status IN ('pending', 'passed', 'quarantined', 'expired', 'damaged'))` | Only `passed` lots can be allocated |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 6.7 `inventory_balances` (Authoritative Stock Snapshot)
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE RESTRICT` | Ownership key |
| `variant_id` | `UUID` | `NOT NULL` | `FK -> product_variants(id) ON DELETE RESTRICT` | Variant key |
| `warehouse_id` | `UUID` | `NOT NULL` | `FK -> warehouses(id) ON DELETE RESTRICT` | Warehouse key |
| `bin_id` | `UUID` | `NOT NULL` | `FK -> warehouse_bins(id)`, composite `FK (bin_id, warehouse_id)` | Prevents bin/warehouse mismatch |
| `lot_id` | `UUID` | `NOT NULL` | `FK -> inventory_lots(id)`, composite `FK (lot_id, seller_id, variant_id, warehouse_id)` | Physically prevents mixing seller stock! |
| `qty_on_hand` | `INTEGER` | `NOT NULL DEFAULT 0` | `CHECK (qty_on_hand >= 0)` | Physical units in bin |
| `qty_reserved` | `INTEGER` | `NOT NULL DEFAULT 0` | `CHECK (qty_reserved >= 0 AND qty_reserved <= qty_on_hand)` | Unbreakable non-negative available guard |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | `UNIQUE (seller_id, variant_id, warehouse_id, bin_id, lot_id)` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | Available to promise = `qty_on_hand - qty_reserved` |

#### 6.8 `inventory_movements` (Immutable Movement Ledger)
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `inventory_balance_id` | `UUID` | `NOT NULL` | `FK -> inventory_balances(id) ON DELETE RESTRICT` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE RESTRICT` | |
| `variant_id` | `UUID` | `NOT NULL` | `FK -> product_variants(id) ON DELETE RESTRICT` | |
| `warehouse_id` | `UUID` | `NOT NULL` | `FK -> warehouses(id) ON DELETE RESTRICT` | |
| `bin_id` | `UUID` | `NOT NULL` | `FK -> warehouse_bins(id) ON DELETE RESTRICT` | |
| `lot_id` | `UUID` | `NOT NULL` | `FK -> inventory_lots(id) ON DELETE RESTRICT` | |
| `movement_type` | `VARCHAR(30)` | `NOT NULL` | `CHECK (movement_type IN ('inbound_receive', 'putaway_in', 'putaway_out', 'bin_transfer_in', 'bin_transfer_out', 'reserve', 'release_reservation', 'pick_dispatch', 'return_restock', 'damage_writeoff', 'cycle_count_adjustment'))` | |
| `qty_on_hand_delta` | `INTEGER` | `NOT NULL` | | Signed change (`+` or `-`) |
| `qty_reserved_delta` | `INTEGER` | `NOT NULL DEFAULT 0` | | Signed change (`+` or `-`) |
| `balance_on_hand_after` | `INTEGER` | `NOT NULL` | `CHECK (balance_on_hand_after >= 0)` | Point-in-time audit balance |
| `balance_reserved_after` | `INTEGER` | `NOT NULL` | `CHECK (balance_reserved_after >= 0 AND balance_reserved_after <= balance_on_hand_after)` | |
| `reference_type` | `VARCHAR(40)` | `NOT NULL` | | `inbound_shipment`, `order`, `shipment`, `return_request`, `adjustment` |
| `reference_id` | `UUID` | `NOT NULL` | | ID of triggering document |
| `reason` | `TEXT` | `NULL` | | Mandatory for manual adjustments |
| `performed_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | Append-only |

#### 6.9 `stock_reservations`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `order_id` | `UUID` | `NOT NULL` | `FK -> orders(id) ON DELETE CASCADE` | |
| `order_item_id` | `UUID` | `NOT NULL` | `FK -> order_items(id) ON DELETE CASCADE` | |
| `inventory_balance_id` | `UUID` | `NOT NULL` | `FK -> inventory_balances(id) ON DELETE RESTRICT` | Specific bin & lot reserved |
| `quantity` | `INTEGER` | `NOT NULL` | `CHECK (quantity > 0)` | |
| `status` | `VARCHAR(25)` | `NOT NULL DEFAULT 'active'` | `CHECK (status IN ('active', 'committed', 'picked', 'released', 'expired'))` | |
| `expires_at` | `TIMESTAMPTZ` | `NULL` | | Set to `+15 min` during `pending_payment`; `NULL` once `committed` |
| `released_at` | `TIMESTAMPTZ` | `NULL` | | |
| `release_reason` | `TEXT` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

---

### Domain 7: Carts & Orders

#### 7.1 `carts`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `customer_id` | `UUID` | `NOT NULL` | `UNIQUE`, `FK -> user_profiles(id) ON DELETE CASCADE` | One persistent cart per customer |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 7.2 `cart_items`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `cart_id` | `UUID` | `NOT NULL` | `FK -> carts(id) ON DELETE CASCADE` | |
| `listing_id` | `UUID` | `NOT NULL` | `FK -> seller_listings(id) ON DELETE CASCADE` | References specific seller offer |
| `quantity` | `INTEGER` | `NOT NULL` | `CHECK (quantity > 0)` | No price stored here; always fetched live |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | `UNIQUE (cart_id, listing_id)` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 7.3 `orders`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `order_number` | `VARCHAR(40)` | `NOT NULL` | `UNIQUE` | Human-readable e.g. `GK-20261206-000123` |
| `customer_id` | `UUID` | `NOT NULL` | `FK -> user_profiles(id) ON DELETE RESTRICT` | |
| `idempotency_key` | `VARCHAR(128)` | `NOT NULL` | `UNIQUE (customer_id, idempotency_key)` | Prevents duplicate checkout |
| `shipping_address_snapshot` | `JSONB` | `NOT NULL` | | Frozen address JSON at checkout |
| `delivery_pincode_id` | `UUID` | `NOT NULL` | `FK -> pincodes(id) ON DELETE RESTRICT` | |
| `status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'pending_payment'` | `CHECK (status IN ('pending_payment', 'confirmed', 'processing', 'partially_shipped', 'shipped', 'delivered', 'cancelled', 'payment_failed', 'refunded'))` | |
| `payment_status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'pending'` | `CHECK (payment_status IN ('pending', 'authorized', 'paid', 'failed', 'partially_refunded', 'refunded'))` | |
| `subtotal_amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (subtotal_amount >= 0)` | Computed server-side |
| `tax_amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (tax_amount >= 0)` | Sum of item GST |
| `shipping_amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (shipping_amount >= 0)` | |
| `discount_amount` | `NUMERIC(12, 2)` | `NOT NULL DEFAULT 0.00` | `CHECK (discount_amount >= 0)` | |
| `total_amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (total_amount >= 0)` | Final payable INR |
| `currency` | `CHAR(3)` | `NOT NULL DEFAULT 'INR'` | | |
| `placed_at` | `TIMESTAMPTZ` | `NULL` | | Timestamp payment confirmed |
| `cancelled_at` | `TIMESTAMPTZ` | `NULL` | | |
| `cancellation_reason` | `TEXT` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 7.4 `order_items` (Multi-Seller Support + Historical Price Preservation)
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `order_id` | `UUID` | `NOT NULL` | `FK -> orders(id) ON DELETE CASCADE` | One order can contain items from multiple sellers |
| `listing_id` | `UUID` | `NOT NULL` | `FK -> seller_listings(id) ON DELETE RESTRICT` | |
| `variant_id` | `UUID` | `NOT NULL` | `FK -> product_variants(id) ON DELETE RESTRICT` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE RESTRICT` | |
| `product_title_snapshot` | `VARCHAR(250)` | `NOT NULL` | | Preserved if catalog title later changes |
| `variant_label_snapshot` | `VARCHAR(120)` | `NOT NULL` | | |
| `sku_snapshot` | `VARCHAR(64)` | `NOT NULL` | | |
| `seller_name_snapshot` | `VARCHAR(200)` | `NOT NULL` | | |
| `quantity` | `INTEGER` | `NOT NULL` | `CHECK (quantity > 0)` | |
| `unit_mrp_snapshot` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (unit_mrp_snapshot > 0)` | |
| `unit_price_snapshot` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (unit_price_snapshot > 0)` | Historical sale price |
| `gst_rate_snapshot` | `NUMERIC(5, 2)` | `NOT NULL` | `CHECK (gst_rate_snapshot >= 0)` | |
| `tax_amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (tax_amount >= 0)` | |
| `line_total` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (line_total > 0)` | |
| `commission_rate_snapshot` | `NUMERIC(5, 2)` | `NOT NULL` | `CHECK (commission_rate_snapshot >= 0)` | Historical commission % |
| `commission_amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (commission_amount >= 0)` | |
| `seller_net_amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (seller_net_amount >= 0)` | `line_total - commission_amount` |
| `fulfilment_status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'pending'` | `CHECK (fulfilment_status IN ('pending', 'allocated', 'picking', 'packed', 'shipped', 'delivered', 'cancelled', 'returned'))` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 7.5 `order_status_history`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `order_id` | `UUID` | `NOT NULL` | `FK -> orders(id) ON DELETE CASCADE` | |
| `from_status` | `VARCHAR(30)` | `NULL` | | |
| `to_status` | `VARCHAR(30)` | `NOT NULL` | | |
| `notes` | `TEXT` | `NULL` | | |
| `changed_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | Append-only |

---

### Domain 8: Warehouse Fulfilment & Multi-Warehouse Shipments

#### 8.1 `pick_tasks`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `task_number` | `VARCHAR(40)` | `NOT NULL` | `UNIQUE` | |
| `order_id` | `UUID` | `NOT NULL` | `FK -> orders(id) ON DELETE RESTRICT` | |
| `warehouse_id` | `UUID` | `NOT NULL` | `FK -> warehouses(id) ON DELETE RESTRICT` | One pick task per warehouse per order |
| `assigned_to` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | Warehouse picker |
| `status` | `VARCHAR(25)` | `NOT NULL DEFAULT 'queued'` | `CHECK (status IN ('queued', 'assigned', 'picking', 'picked', 'cancelled'))` | |
| `started_at` | `TIMESTAMPTZ` | `NULL` | | |
| `completed_at` | `TIMESTAMPTZ` | `NULL` | | `UNIQUE (order_id, warehouse_id)` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 8.2 `pick_task_items`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `pick_task_id` | `UUID` | `NOT NULL` | `FK -> pick_tasks(id) ON DELETE CASCADE` | |
| `order_item_id` | `UUID` | `NOT NULL` | `FK -> order_items(id) ON DELETE RESTRICT` | |
| `stock_reservation_id` | `UUID` | `NOT NULL` | `UNIQUE`, `FK -> stock_reservations(id) ON DELETE RESTRICT` | Links picker directly to reserved bin & lot |
| `bin_id` | `UUID` | `NOT NULL` | `FK -> warehouse_bins(id) ON DELETE RESTRICT` | |
| `lot_id` | `UUID` | `NOT NULL` | `FK -> inventory_lots(id) ON DELETE RESTRICT` | |
| `qty_to_pick` | `INTEGER` | `NOT NULL` | `CHECK (qty_to_pick > 0)` | |
| `qty_picked` | `INTEGER` | `NOT NULL DEFAULT 0` | `CHECK (qty_picked >= 0 AND qty_picked <= qty_to_pick)` | |
| `status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'pending'` | `CHECK (status IN ('pending', 'picked', 'short_picked'))` | |
| `picked_at` | `TIMESTAMPTZ` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 8.3 `shipments` (Multiple Warehouse Shipments Per Single Customer Order)
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `shipment_number` | `VARCHAR(40)` | `NOT NULL` | `UNIQUE` | e.g., `SHP-20261206-00088` |
| `order_id` | `UUID` | `NOT NULL` | `FK -> orders(id) ON DELETE RESTRICT` | 1 Order -> N Shipments |
| `warehouse_id` | `UUID` | `NOT NULL` | `FK -> warehouses(id) ON DELETE RESTRICT` | Origin GramaKart warehouse |
| `pick_task_id` | `UUID` | `NULL` | `FK -> pick_tasks(id) ON DELETE SET NULL` | |
| `status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'pending_pack'` | `CHECK (status IN ('pending_pack', 'packed', 'ready_for_dispatch', 'dispatched', 'in_transit', 'out_for_delivery', 'delivered', 'delivery_failed', 'returned_to_origin', 'cancelled'))` | |
| `carrier_name` | `VARCHAR(100)` | `NULL` | | e.g., Delhivery, India Post, GramaKart Fleet |
| `awb_tracking_number` | `VARCHAR(100)` | `NULL` | | Waybill number |
| `package_weight_grams` | `INTEGER` | `NULL` | `CHECK (package_weight_grams IS NULL OR package_weight_grams > 0)` | |
| `package_dimensions_cm` | `VARCHAR(60)` | `NULL` | | e.g., `30x20x15` |
| `packed_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `packed_at` | `TIMESTAMPTZ` | `NULL` | | |
| `dispatched_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `dispatched_at` | `TIMESTAMPTZ` | `NULL` | | Triggers stock deduction |
| `delivered_at` | `TIMESTAMPTZ` | `NULL` | | Starts seller settlement eligibility window |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 8.4 `shipment_items`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `shipment_id` | `UUID` | `NOT NULL` | `FK -> shipments(id) ON DELETE CASCADE` | |
| `order_item_id` | `UUID` | `NOT NULL` | `FK -> order_items(id) ON DELETE RESTRICT` | |
| `lot_id` | `UUID` | `NOT NULL` | `FK -> inventory_lots(id) ON DELETE RESTRICT` | Lot traceability down to customer parcel |
| `quantity` | `INTEGER` | `NOT NULL` | `CHECK (quantity > 0)` | `UNIQUE (shipment_id, order_item_id, lot_id)` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 8.5 `shipment_tracking_events`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `shipment_id` | `UUID` | `NOT NULL` | `FK -> shipments(id) ON DELETE CASCADE` | |
| `status` | `VARCHAR(30)` | `NOT NULL` | | |
| `location` | `VARCHAR(150)` | `NULL` | | e.g., `Madurai Hub`, `Trichy Sort Center` |
| `description` | `TEXT` | `NOT NULL` | | |
| `event_time` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `recorded_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | Append-only timeline |

---

### Domain 9: Payments, Returns, Refunds & Seller Settlements

#### 9.1 `payments`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `order_id` | `UUID` | `NOT NULL` | `FK -> orders(id) ON DELETE RESTRICT` | |
| `payment_provider` | `VARCHAR(40)` | `NOT NULL` | `CHECK (payment_provider IN ('razorpay', 'stripe', 'upi_mock', 'cod'))` | |
| `provider_order_id` | `VARCHAR(128)` | `NULL` | | Gateway order ID |
| `provider_payment_id` | `VARCHAR(128)` | `NULL` | `UNIQUE` | Gateway transaction ID |
| `idempotency_key` | `VARCHAR(128)` | `NOT NULL` | `UNIQUE` | Prevents duplicate payment creation |
| `amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (amount > 0)` | Must equal `orders.total_amount` |
| `currency` | `CHAR(3)` | `NOT NULL DEFAULT 'INR'` | | |
| `payment_method` | `VARCHAR(40)` | `NULL` | | `upi`, `card`, `netbanking`, `cod` |
| `status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'initiated'` | `CHECK (status IN ('initiated', 'pending', 'captured', 'failed', 'refunded'))` | |
| `failure_reason` | `TEXT` | `NULL` | | |
| `paid_at` | `TIMESTAMPTZ` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 9.2 `payment_webhook_events` (Deduplication Guard)
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `provider` | `VARCHAR(40)` | `NOT NULL` | | |
| `provider_event_id` | `VARCHAR(150)` | `NOT NULL` | `UNIQUE (provider, provider_event_id)` | Rejects duplicate webhook replays cleanly |
| `event_type` | `VARCHAR(80)` | `NOT NULL` | | e.g., `payment.captured` |
| `payload` | `JSONB` | `NOT NULL` | | Raw verified event payload |
| `processing_status` | `VARCHAR(25)` | `NOT NULL DEFAULT 'received'` | `CHECK (processing_status IN ('received', 'processed', 'ignored', 'failed'))` | |
| `error_message` | `TEXT` | `NULL` | | |
| `processed_at` | `TIMESTAMPTZ` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 9.3 `return_requests`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `return_number` | `VARCHAR(40)` | `NOT NULL` | `UNIQUE` | |
| `order_id` | `UUID` | `NOT NULL` | `FK -> orders(id) ON DELETE RESTRICT` | |
| `customer_id` | `UUID` | `NOT NULL` | `FK -> user_profiles(id) ON DELETE RESTRICT` | |
| `warehouse_id` | `UUID` | `NOT NULL` | `FK -> warehouses(id) ON DELETE RESTRICT` | Warehouse receiving the return |
| `reason_category` | `VARCHAR(40)` | `NOT NULL` | `CHECK (reason_category IN ('damaged', 'expired', 'wrong_item', 'quality_issue', 'missing_parts', 'other'))` | |
| `customer_notes` | `TEXT` | `NULL` | | |
| `evidence_image_paths` | `JSONB` | `NOT NULL DEFAULT '[]'::jsonb` | | Private `return-evidence` paths |
| `status` | `VARCHAR(30)` | `NOT NULL DEFAULT 'requested'` | `CHECK (status IN ('requested', 'approved', 'rejected', 'pickup_scheduled', 'received_at_warehouse', 'inspected', 'refunded', 'closed'))` | |
| `reviewed_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | Admin reviewer |
| `reviewed_at` | `TIMESTAMPTZ` | `NULL` | | |
| `resolution_notes` | `TEXT` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 9.4 `return_items`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `return_request_id` | `UUID` | `NOT NULL` | `FK -> return_requests(id) ON DELETE CASCADE` | |
| `order_item_id` | `UUID` | `NOT NULL` | `FK -> order_items(id) ON DELETE RESTRICT` | |
| `shipment_item_id` | `UUID` | `NULL` | `FK -> shipment_items(id) ON DELETE RESTRICT` | |
| `quantity` | `INTEGER` | `NOT NULL` | `CHECK (quantity > 0)` | |
| `inspection_outcome` | `VARCHAR(30)` | `NULL` | `CHECK (inspection_outcome IN ('pending', 'restockable', 'damaged_writeoff', 'return_to_seller'))` | Filled by warehouse QC |
| `restocked_lot_id` | `UUID` | `NULL` | `FK -> inventory_lots(id) ON DELETE SET NULL` | Lot created/restocked if good |
| `refund_amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (refund_amount >= 0)` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 9.5 `refunds`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `return_request_id` | `UUID` | `NULL` | `FK -> return_requests(id) ON DELETE RESTRICT` | Nullable for pre-dispatch cancel refunds |
| `order_id` | `UUID` | `NOT NULL` | `FK -> orders(id) ON DELETE RESTRICT` | |
| `payment_id` | `UUID` | `NOT NULL` | `FK -> payments(id) ON DELETE RESTRICT` | |
| `provider_refund_id` | `VARCHAR(128)` | `NULL` | `UNIQUE` | |
| `amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (amount > 0)` | |
| `status` | `VARCHAR(25)` | `NOT NULL DEFAULT 'initiated'` | `CHECK (status IN ('initiated', 'processing', 'succeeded', 'failed'))` | |
| `processed_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `processed_at` | `TIMESTAMPTZ` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 9.6 `seller_ledger_entries`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE RESTRICT` | |
| `order_item_id` | `UUID` | `NULL` | `FK -> order_items(id) ON DELETE RESTRICT` | |
| `return_item_id` | `UUID` | `NULL` | `FK -> return_items(id) ON DELETE RESTRICT` | |
| `entry_type` | `VARCHAR(30)` | `NOT NULL` | `CHECK (entry_type IN ('sale_credit', 'commission_debit', 'return_clawback', 'commission_reversal', 'shipping_recovery', 'payout_debit', 'manual_adjustment'))` | |
| `amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (amount <> 0)` | `+` credit, `-` debit |
| `balance_after` | `NUMERIC(12, 2)` | `NOT NULL` | | Running seller balance |
| `eligibility_status` | `VARCHAR(25)` | `NOT NULL DEFAULT 'held'` | `CHECK (eligibility_status IN ('held', 'eligible', 'settled', 'reversed'))` | Moves to `eligible` after return window |
| `eligible_at` | `TIMESTAMPTZ` | `NULL` | | `delivered_at + 7 days` |
| `description` | `TEXT` | `NOT NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 9.7 `seller_payouts`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `payout_reference` | `VARCHAR(50)` | `NOT NULL` | `UNIQUE` | e.g., `PAY-20261206-0014` |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE RESTRICT` | |
| `gross_sales_amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (gross_sales_amount >= 0)` | |
| `commission_deducted` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (commission_deducted >= 0)` | |
| `adjustments_amount` | `NUMERIC(12, 2)` | `NOT NULL DEFAULT 0.00` | | Clawbacks / manual adjustments |
| `net_payout_amount` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (net_payout_amount > 0)` | Amount transferred to seller bank |
| `status` | `VARCHAR(25)` | `NOT NULL DEFAULT 'pending'` | `CHECK (status IN ('pending', 'processing', 'completed', 'failed'))` | |
| `bank_utr_number` | `VARCHAR(64)` | `NULL` | | NEFT/IMPS/RTGS UTR reference |
| `initiated_by` | `UUID` | `NULL` | `FK -> user_profiles(id) ON DELETE SET NULL` | |
| `paid_at` | `TIMESTAMPTZ` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 9.8 `seller_payout_items`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `payout_id` | `UUID` | `NOT NULL` | `FK -> seller_payouts(id) ON DELETE CASCADE` | |
| `ledger_entry_id` | `UUID` | `NOT NULL` | `UNIQUE`, `FK -> seller_ledger_entries(id) ON DELETE RESTRICT` | Guarantees no ledger line is ever paid twice |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

---

### Domains 11 & 12: Rural Manufacturing ERP (Raw Materials, Suppliers, BOM, Production Orders)

#### 11.1 `suppliers`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | Private to owning seller |
| `name` | `VARCHAR(200)` | `NOT NULL` | | e.g., Erode Turmeric Growers Association |
| `contact_person` | `VARCHAR(150)` | `NULL` | | |
| `phone` | `VARCHAR(20)` | `NULL` | | |
| `email` | `VARCHAR(255)` | `NULL` | | |
| `gstin` | `VARCHAR(15)` | `NULL` | | |
| `address` | `TEXT` | `NULL` | | |
| `district_id` | `UUID` | `NULL` | `FK -> districts(id) ON DELETE SET NULL` | |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 11.2 `raw_materials`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | |
| `primary_supplier_id` | `UUID` | `NULL` | `FK -> suppliers(id) ON DELETE SET NULL` | |
| `material_code` | `VARCHAR(50)` | `NOT NULL` | | `UNIQUE (seller_id, material_code)` |
| `name` | `VARCHAR(200)` | `NOT NULL` | | |
| `unit_of_measure` | `VARCHAR(20)` | `NOT NULL` | `CHECK (unit_of_measure IN ('g', 'kg', 'ml', 'l', 'piece', 'meter', 'roll', 'bag'))` | |
| `qty_on_hand` | `NUMERIC(12, 3)` | `NOT NULL DEFAULT 0.000` | `CHECK (qty_on_hand >= 0)` | Never negative |
| `reorder_level` | `NUMERIC(12, 3)` | `NOT NULL DEFAULT 0.000` | `CHECK (reorder_level >= 0)` | Low-stock ERP alert threshold |
| `unit_cost` | `NUMERIC(12, 2)` | `NOT NULL DEFAULT 0.00` | `CHECK (unit_cost >= 0)` | Latest/weighted cost in INR |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 11.3 `raw_material_purchases`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | |
| `supplier_id` | `UUID` | `NOT NULL` | `FK -> suppliers(id) ON DELETE RESTRICT` | |
| `raw_material_id` | `UUID` | `NOT NULL` | `FK -> raw_materials(id) ON DELETE RESTRICT` | |
| `invoice_number` | `VARCHAR(80)` | `NULL` | | |
| `quantity` | `NUMERIC(12, 3)` | `NOT NULL` | `CHECK (quantity > 0)` | |
| `unit_cost` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (unit_cost >= 0)` | |
| `total_cost` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (total_cost >= 0)` | |
| `purchased_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 11.4 `raw_material_movements`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | Append-only raw material ledger |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | |
| `raw_material_id` | `UUID` | `NOT NULL` | `FK -> raw_materials(id) ON DELETE RESTRICT` | |
| `movement_type` | `VARCHAR(30)` | `NOT NULL` | `CHECK (movement_type IN ('purchase_in', 'production_issue', 'wastage_out', 'adjustment'))` | |
| `quantity_delta` | `NUMERIC(12, 3)` | `NOT NULL` | | |
| `balance_after` | `NUMERIC(12, 3)` | `NOT NULL` | `CHECK (balance_after >= 0)` | |
| `reference_type` | `VARCHAR(40)` | `NOT NULL` | | `raw_material_purchase`, `production_order`, `adjustment` |
| `reference_id` | `UUID` | `NOT NULL` | | |
| `notes` | `TEXT` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 12.1 `bom_items` (Bill of Materials)
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | |
| `variant_id` | `UUID` | `NOT NULL` | `FK -> product_variants(id) ON DELETE RESTRICT` | Finished SKU being manufactured |
| `raw_material_id` | `UUID` | `NOT NULL` | `FK -> raw_materials(id) ON DELETE RESTRICT` | |
| `qty_per_unit` | `NUMERIC(12, 3)` | `NOT NULL` | `CHECK (qty_per_unit > 0)` | Quantity needed per 1 finished unit |
| `wastage_percent` | `NUMERIC(5, 2)` | `NOT NULL DEFAULT 0.00` | `CHECK (wastage_percent >= 0 AND wastage_percent <= 100)` | Expected process loss |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | `UNIQUE (seller_id, variant_id, raw_material_id)` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 12.2 `production_orders`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `production_number` | `VARCHAR(40)` | `NOT NULL` | `UNIQUE` | e.g., `PRD-20261206-0012` |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE RESTRICT` | |
| `variant_id` | `UUID` | `NOT NULL` | `FK -> product_variants(id) ON DELETE RESTRICT` | |
| `planned_qty` | `INTEGER` | `NOT NULL` | `CHECK (planned_qty > 0)` | |
| `produced_good_qty` | `INTEGER` | `NOT NULL DEFAULT 0` | `CHECK (produced_good_qty >= 0)` | |
| `rejected_qty` | `INTEGER` | `NOT NULL DEFAULT 0` | `CHECK (rejected_qty >= 0)` | |
| `status` | `VARCHAR(25)` | `NOT NULL DEFAULT 'planned'` | `CHECK (status IN ('planned', 'in_progress', 'completed', 'cancelled'))` | |
| `target_warehouse_id` | `UUID` | `NULL` | `FK -> warehouses(id) ON DELETE SET NULL` | Intended GramaKart hub for finished batch |
| `scheduled_start_date` | `DATE` | `NULL` | | |
| `scheduled_end_date` | `DATE` | `NULL` | | |
| `completed_at` | `TIMESTAMPTZ` | `NULL` | | |
| `notes` | `TEXT` | `NULL` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 12.3 `production_material_consumptions`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `production_order_id` | `UUID` | `NOT NULL` | `FK -> production_orders(id) ON DELETE CASCADE` | |
| `raw_material_id` | `UUID` | `NOT NULL` | `FK -> raw_materials(id) ON DELETE RESTRICT` | |
| `planned_qty` | `NUMERIC(12, 3)` | `NOT NULL` | `CHECK (planned_qty >= 0)` | Computed from BOM at start |
| `actual_consumed_qty` | `NUMERIC(12, 3)` | `NOT NULL DEFAULT 0.000` | `CHECK (actual_consumed_qty >= 0)` | Reconciled on completion |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | `UNIQUE (production_order_id, raw_material_id)` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

---

### Domain 13: Sales History & AI Predictions

#### 13.1 `sales_history_daily`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | Clean tabular training data for `pandas` |
| `sales_date` | `DATE` | `NOT NULL` | | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | |
| `variant_id` | `UUID` | `NOT NULL` | `FK -> product_variants(id) ON DELETE CASCADE` | |
| `warehouse_id` | `UUID` | `NULL` | `FK -> warehouses(id) ON DELETE SET NULL` | |
| `district_id` | `UUID` | `NULL` | `FK -> districts(id) ON DELETE SET NULL` | |
| `units_sold` | `INTEGER` | `NOT NULL DEFAULT 0` | `CHECK (units_sold >= 0)` | |
| `gross_revenue` | `NUMERIC(12, 2)` | `NOT NULL DEFAULT 0.00` | `CHECK (gross_revenue >= 0)` | |
| `avg_selling_price` | `NUMERIC(12, 2)` | `NOT NULL DEFAULT 0.00` | `CHECK (avg_selling_price >= 0)` | |
| `stockout_hours` | `SMALLINT` | `NOT NULL DEFAULT 0` | `CHECK (stockout_hours BETWEEN 0 AND 24)` | Censored-demand feature for ML |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | `UNIQUE NULLS NOT DISTINCT (sales_date, seller_id, variant_id, warehouse_id, district_id)` |

#### 13.2 `ai_model_artifacts`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `model_name` | `VARCHAR(80)` | `NOT NULL` | | `demand_forecaster_rf`, `catalog_classifier_tfidf` |
| `model_version` | `VARCHAR(40)` | `NOT NULL` | `UNIQUE (model_name, model_version)` | e.g., `v20261206_01` |
| `algorithm` | `VARCHAR(80)` | `NOT NULL` | | `scikit-learn` estimator name |
| `storage_path` | `TEXT` | `NOT NULL` | | `.joblib` artifact path in `ai-models` bucket |
| `metrics` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | | `{"mae": 1.82, "rmse": 2.41}` |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | | |
| `trained_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 13.3 `demand_forecasts`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | |
| `variant_id` | `UUID` | `NOT NULL` | `FK -> product_variants(id) ON DELETE CASCADE` | |
| `warehouse_id` | `UUID` | `NULL` | `FK -> warehouses(id) ON DELETE SET NULL` | |
| `model_artifact_id` | `UUID` | `NULL` | `FK -> ai_model_artifacts(id) ON DELETE SET NULL` | `NULL` when heuristic fallback is used |
| `forecast_date` | `DATE` | `NOT NULL` | | Date forecast was produced |
| `horizon_days` | `INTEGER` | `NOT NULL` | `CHECK (horizon_days IN (7, 14, 30, 60, 90))` | |
| `predicted_units` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (predicted_units >= 0)` | |
| `confidence_low` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (confidence_low >= 0)` | |
| `confidence_high` | `NUMERIC(12, 2)` | `NOT NULL` | `CHECK (confidence_high >= confidence_low)` | |
| `feature_summary` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | | Top drivers & cold-start indicator |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 13.4 `inventory_predictions`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | |
| `variant_id` | `UUID` | `NOT NULL` | `FK -> product_variants(id) ON DELETE CASCADE` | |
| `warehouse_id` | `UUID` | `NULL` | `FK -> warehouses(id) ON DELETE SET NULL` | |
| `model_artifact_id` | `UUID` | `NULL` | `FK -> ai_model_artifacts(id) ON DELETE SET NULL` | |
| `prediction_date` | `DATE` | `NOT NULL` | | |
| `current_available_qty` | `INTEGER` | `NOT NULL` | `CHECK (current_available_qty >= 0)` | Snapshot of `qty_on_hand - qty_reserved` |
| `predicted_daily_demand` | `NUMERIC(10, 2)` | `NOT NULL` | `CHECK (predicted_daily_demand >= 0)` | |
| `estimated_days_to_stockout` | `NUMERIC(10, 2)` | `NULL` | | `NULL` if daily demand is `0` |
| `stockout_risk_level` | `VARCHAR(20)` | `NOT NULL` | `CHECK (stockout_risk_level IN ('low', 'medium', 'high', 'critical'))` | |
| `recommended_restock_qty` | `INTEGER` | `NOT NULL` | `CHECK (recommended_restock_qty >= 0)` | Warehouse replenishment target |
| `recommended_production_qty` | `INTEGER` | `NOT NULL DEFAULT 0` | `CHECK (recommended_production_qty >= 0)` | Direct ERP production signal |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

#### 13.5 `ai_catalog_generations`
| Column | Type | Nullable / Default | Constraints & Keys | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | `NOT NULL DEFAULT gen_random_uuid()` | `PK` | |
| `seller_id` | `UUID` | `NOT NULL` | `FK -> sellers(id) ON DELETE CASCADE` | |
| `input_keywords` | `TEXT` | `NOT NULL` | | Seller raw input (e.g., "karur handloom cotton towel 500gsm") |
| `input_attributes` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | | |
| `suggested_category_id` | `UUID` | `NULL` | `FK -> categories(id) ON DELETE SET NULL` | Predicted via TF-IDF classifier |
| `suggested_title` | `VARCHAR(250)` | `NOT NULL` | | |
| `suggested_description` | `TEXT` | `NOT NULL` | | |
| `suggested_hsn_code` | `VARCHAR(8)` | `NULL` | | |
| `suggested_attributes` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | | |
| `suggested_price_min` | `NUMERIC(12, 2)` | `NULL` | | Derived from category/variant price band |
| `suggested_price_max` | `NUMERIC(12, 2)` | `NULL` | | |
| `confidence_score` | `NUMERIC(5, 4)` | `NULL` | `CHECK (confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1))` | |
| `linked_catalog_product_id` | `UUID` | `NULL` | `FK -> catalog_products(id) ON DELETE SET NULL` | Set if seller accepts draft |
| `status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'draft'` | `CHECK (status IN ('draft', 'accepted', 'discarded'))` | |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT NOW()` | | |

---

## 4. Critical Indexing Strategy

Beyond primary-key and `UNIQUE` indexes created automatically by PostgreSQL, migrations will explicitly create these performance indexes:

| Index Name | Table & Columns | Purpose |
| :--- | :--- | :--- |
| `idx_catalog_products_active_search` | `catalog_products(category_id, origin_district_id)` `WHERE moderation_status = 'approved' AND is_active = TRUE` | Fast storefront filtering |
| `idx_catalog_products_trgm_title` | `catalog_products USING gin (title gin_trgm_ops)` | Fuzzy typo-tolerant product search (`pg_trgm`) |
| `idx_seller_listings_variant_active` | `seller_listings(variant_id, selling_price)` `WHERE approval_status = 'approved' AND is_active = TRUE` | Instant lowest-offer and offer comparison sorting |
| `idx_inventory_alloc_lookup` | `inventory_balances(seller_id, variant_id, warehouse_id)` `WHERE (qty_on_hand - qty_reserved) > 0` | Hot path for checkout reservation & storefront stock sum |
| `idx_stock_reservations_expiry` | `stock_reservations(expires_at)` `WHERE status = 'active'` | Fast sweep of expired unpaid reservations |
| `idx_inventory_movements_ref` | `inventory_movements(warehouse_id, created_at DESC)` and `(reference_type, reference_id)` | Warehouse audit log queries |
| `idx_orders_customer_recent` | `orders(customer_id, created_at DESC)` | Customer order history |
| `idx_order_items_seller` | `order_items(seller_id, created_at DESC)` | Seller order view |
| `idx_seller_ledger_eligible` | `seller_ledger_entries(seller_id, eligibility_status, eligible_at)` | Fast settlement payout batching |
| `idx_sales_history_ml` | `sales_history_daily(seller_id, variant_id, sales_date DESC)` | Fast `pandas` feature extraction for ML models |

---

## 5. SQL Migration Ordering & Dependency Notes

Notice two forward-reference relationships across domains that must be ordered carefully in `supabase/migrations/`:

1. **`inbound_shipment_items.production_order_id` -> `production_orders(id)`**:
   - Create `production_orders` BEFORE adding the foreign key constraint on `inbound_shipment_items`, OR add `ALTER TABLE inbound_shipment_items ADD CONSTRAINT fk_inbound_items_production_order FOREIGN KEY (production_order_id) REFERENCES production_orders(id) ON DELETE SET NULL;` inside the Manufacturing ERP migration (`0007_manufacturing_erp.sql`).
2. **`product_reviews.order_item_id` -> `order_items(id)`**:
   - Create `product_reviews` AFTER `order_items` (`0005_carts_orders_fulfilment.sql` or `0006_payments_returns_settlements.sql`), even though conceptually reviews belong to Catalog.
3. **`seller_ledger_entries.return_item_id` -> `return_items(id)`**:
   - Create `return_requests` and `return_items` BEFORE `seller_ledger_entries`.

### Recommended Migration Sequence
1. `0001_extensions_and_geography.sql` (`pgcrypto`, `pg_trgm`, `set_updated_at()` trigger function, `states`, `districts`, `pincodes`)
2. `0002_users_roles_and_warehouses_base.sql` (`user_profiles`, `user_roles`, `user_addresses`, `warehouses`, `warehouse_zones`, `warehouse_bins`, `warehouse_staff_assignments`, `warehouse_serviceability`)
3. `0003_sellers_and_onboarding.sql` (`sellers`, `seller_documents`, `seller_status_history`)
4. `0004_catalog_variants_and_listings.sql` (`categories`, `catalog_products`, `product_variants`, `seller_listings`, `commission_rules`)
5. `0005_inventory_core.sql` (`inbound_shipments`, `inbound_shipment_items` [FK to `production_orders` added in `0007`], `inventory_lots`, `inventory_balances`, `inventory_movements`)
6. `0006_carts_orders_fulfilment.sql` (`carts`, `cart_items`, `orders`, `order_items`, `order_status_history`, `stock_reservations`, `pick_tasks`, `pick_task_items`, `shipments`, `shipment_items`, `shipment_tracking_events`, `product_reviews`)
7. `0007_payments_returns_settlements.sql` (`payments`, `payment_webhook_events`, `return_requests`, `return_items`, `refunds`, `seller_ledger_entries`, `seller_payouts`, `seller_payout_items`)
8. `0008_manufacturing_erp.sql` (`suppliers`, `raw_materials`, `raw_material_purchases`, `raw_material_movements`, `bom_items`, `production_orders`, `production_material_consumptions`, plus `ALTER TABLE inbound_shipment_items` FK)
9. `0009_sales_history_and_ai.sql` (`sales_history_daily`, `ai_model_artifacts`, `demand_forecasts`, `inventory_predictions`, `ai_catalog_generations`)
10. `0010_rls_and_storage_policies.sql` (Enable RLS across all tables + private storage bucket policies for `seller-documents`, `return-evidence`, `ai-models`, and public read for `product-images`)

---

## 6. Row-Level Security (RLS) Baseline Plan

Although FastAPI mediates all business writes, enabling RLS in `0010_rls_and_storage_policies.sql` guarantees defense-in-depth if any Supabase client key is ever queried directly:
- **Public Read:** `states`, `districts`, `pincodes`, `categories`, approved `catalog_products`, `product_variants`, approved `seller_listings`, visible `product_reviews`.
- **Self-Owned Read/Write (`auth.uid()`):** `user_profiles`, `user_addresses`, `carts`, `cart_items`.
- **Restricted / Backend-Mediated:** All inventory mutations, orders, payments, warehouse operations, settlements, seller documents, ERP tables, and AI artifacts default to **deny direct anon/authenticated writes**; reads are scoped to `auth.uid()` ownership or `admin` role claims while FastAPI enforces full RBAC and invariants.
