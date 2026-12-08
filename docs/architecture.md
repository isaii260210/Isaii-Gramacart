# GramaKart — System Architecture & Technical Blueprint

> **Purpose of this document:** This is the architectural blueprint for **GramaKart**, an AI-powered multi-vendor marketplace, platform-fulfilled warehouse operations system, and rural manufacturing ERP. It is written both as an engineering specification and a beginner-friendly mentorship guide explaining *why* each decision exists before implementation begins.

---

## 1. Executive Summary & Architectural Philosophy

### 1.1 What GramaKart Does
GramaKart bridges rural producers (artisans, Farmer Producer Organizations, Self-Help Groups, and MSMEs) with urban and regional buyers through four interconnected pillars:
1. **Shared Multi-Vendor Marketplace (Customer):** Buyers browse one clean product catalog, compare multiple verified seller offers on the same product, check out in a single cart across multiple sellers, and track multi-warehouse deliveries.
2. **Platform-Fulfilled Logistics (Warehouse):** Sellers do not ship directly to end customers. They dispatch bulk stock to central GramaKart warehouses. Warehouse staff receive, inspect, bin-store, pick, pack, and ship customer orders.
3. **Rural Manufacturing ERP (Seller):** Manufacturers manage suppliers, raw materials, Bills of Materials (BOM), and production orders, converting produced batches directly into warehouse inward shipments.
4. **Applied AI Copilot (Seller & Admin):** Built on Python (`pandas`, `NumPy`, `scikit-learn`, `joblib`), the AI layer provides demand forecasting, stockout/restock prediction, and assisted catalog drafting.

### 1.2 Why a Modular Monolith?
For a hackathon and early production launch, we deliberately choose a **Modular Monolith** over microservices:

| Concern | Microservices | Modular Monolith (Chosen) |
| :--- | :--- | :--- |
| **Transactional Checkout** | Requires fragile distributed sagas across Inventory, Orders, and Payments | Single PostgreSQL ACID transaction (`BEGIN ... COMMIT`) prevents overselling cleanly |
| **Development Speed** | High boilerplate (service discovery, message brokers, multiple deployments) | One FastAPI codebase organized by clear domain modules (`catalog`, `inventory`, `orders`, `erp`, `ai`) |
| **Debugging & Testing** | Requires running 6+ services locally | Single `pytest` test suite and single local server |
| **Future Extraction** | Hard to change boundaries early | Strict `Router -> Service -> Repository` boundaries allow extracting `ai` or `warehouse` later if needed |

---

## 2. Fixed Technology Stack

| Layer | Technology | Role in GramaKart |
| :--- | :--- | :--- |
| **Frontend Web App** | React, TypeScript, Vite | Single-page application with strict compile-time type safety |
| **Routing & State** | React Router, Axios | Role-segmented routes and centralized HTTP client with auth interceptors |
| **UI & Charts** | Tailwind CSS, Lucide React, Recharts | Responsive Indian marketplace styling, clean iconography, ERP/AI analytics charts |
| **Backend API** | Python, FastAPI, Pydantic v2 | Modular REST API (`/api/v1`) with automatic OpenAPI docs and strict validation |
| **Data Access** | SQLAlchemy 2.x | ORM models and repository queries mapped 1:1 to Supabase PostgreSQL schema |
| **Testing** | Pytest | Unit tests for business math and integration tests for transactional inventory/checkout |
| **Database** | Supabase PostgreSQL | Authoritative relational store with UUIDs, `NUMERIC` currency, constraints, and RLS |
| **Auth** | Supabase Auth | Handles signup, login, OTP/email verification, and signed JWT issuance |
| **File Storage** | Supabase Storage | Public product images + **private** KYC/evidence documents accessed via signed URLs |
| **Schema Versioning** | Supabase SQL Migrations (`supabase/migrations/`) | Authoritative DDL source of truth (SQLAlchemy mirrors migrations, never replaces them) |
| **AI / ML Engine** | pandas, NumPy, scikit-learn, joblib | Tabular feature engineering, demand/inventory models, and TF-IDF catalog assistant |

---

## 3. High-Level System Architecture

```mermaid
flowchart LR
    subgraph Client["Browser Client (React + TypeScript + Vite)"]
        CustUI["Customer Storefront"]
        SellUI["Seller & ERP Portal"]
        WhUI["Warehouse Staff Console"]
        AdminUI["Admin Operations"]
    end

    subgraph Supabase["Supabase Managed Platform"]
        SupaAuth["Supabase Auth (JWT Issuer)"]
        SupaDB[("Supabase PostgreSQL")]
        SupaStore["Supabase Storage (Public & Private Buckets)"]
    end

    subgraph Backend["FastAPI Modular Monolith (/api/v1)"]
        AuthMW["JWT & RBAC Middleware"]
        Routers["Domain Routers"]
        Services["Business Services (Checkout, Fulfilment, ERP, Settlement)"]
        Repos["SQLAlchemy Repositories"]
        AIEngine["AI Engine (pandas + scikit-learn + joblib)"]
    end

    PayGW["Payment Gateway (Razorpay / Sandbox)"]

    Client -- "1. Login / Get JWT" --> SupaAuth
    Client -- "2. API Requests + Bearer JWT" --> AuthMW
    AuthMW --> Routers --> Services
    Services --> Repos --> SupaDB
    Services --> AIEngine
    AIEngine -- "Load/Save Artifacts & Reads" --> SupaStore
    Services -- "Signed Upload/Download URLs" --> SupaStore
    Services -- "Create Payment Order" --> PayGW
    PayGW -- "Signed Webhook (Deduplicated)" --> Routers
```

### Key Architectural Rules Demonstrated Above
1. **The frontend never writes directly to critical business tables.** While Supabase provides client SDKs (`supabase-js`), all marketplace transactions (cart checkout, stock reservations, warehouse moves, settlements, admin approvals) flow through FastAPI `/api/v1` so business invariants cannot be bypassed from browser DevTools.
2. **Supabase Auth handles identity; FastAPI handles authorization.** The frontend signs in using Supabase Auth, receives a JWT, and sends `Authorization: Bearer <token>` on every API call. FastAPI cryptographically verifies that JWT and loads application roles from PostgreSQL.
3. **Never expose the `SUPABASE_SERVICE_ROLE_KEY` to the frontend.** Only the FastAPI backend holds the service-role key (used solely for backend admin operations like generating signed URLs for private KYC documents or managing storage).

---

## 4. Workspace Inspection & Proposed Folder Structure

### 4.1 Inspection Findings
Inspection of `d:\isaii` confirmed that the workspace is currently an **empty greenfield directory** (`0` files and `0` subdirectories). Because no legacy files or folders exist yet, **every folder below is currently missing** and will be created in Phase 2 in the exact modular structure below (aside from `docs/`, which is created during Phase 1).

### 4.2 Proposed Repository Structure & Comparison

| Proposed Path | Status in `d:\isaii` | Purpose |
| :--- | :--- | :--- |
| `docs/` | **Created in Phase 1** | Architecture, database schema, API spec, and roadmap |
| `supabase/` | Missing | Supabase local CLI config and SQL migrations |
| `supabase/migrations/` | Missing | Authoritative numbered SQL migrations (`0001_...sql`) |
| `supabase/seed/` | Missing | Optional Tamil Nadu demo seed data scripts |
| `backend/` | Missing | FastAPI modular monolith root |
| `backend/app/` | Missing | Main Python application package |
| `backend/app/core/` | Missing | Settings/env config, database session, Supabase JWT verification, RBAC guards, exceptions |
| `backend/app/models/` | Missing | SQLAlchemy 2.x models mapped 1:1 to `supabase/migrations/` |
| `backend/app/schemas/` | Missing | Pydantic request/response DTOs and validation rules |
| `backend/app/repositories/` | Missing | Pure SQLAlchemy data-access & locking queries (`FOR UPDATE`, ledger inserts) |
| `backend/app/services/` | Missing | Domain business logic (checkout reservation, warehouse ops, ERP, settlements) |
| `backend/app/api/v1/` | Missing | FastAPI routers grouped by domain (`catalog`, `orders`, `seller`, `warehouse`, `admin`, etc.) |
| `backend/app/ai/` | Missing | `pandas`, `NumPy`, `scikit-learn`, `joblib` pipelines, model training, inference |
| `backend/tests/` | Missing | `pytest` unit & integration tests (reservations, checkout, webhooks, ERP, RBAC) |
| `frontend/` | Missing | React + TypeScript + Vite SPA root |
| `frontend/src/app/` | Missing | Router setup, Auth context, Role guard components |
| `frontend/src/layouts/` | Missing | 4 distinct layouts: `CustomerLayout`, `SellerLayout`, `WarehouseLayout`, `AdminLayout` |
| `frontend/src/pages/` | Missing | Page components organized by role (`customer/`, `seller/`, `warehouse/`, `admin/`, `auth/`) |
| `frontend/src/components/` | Missing | Reusable UI primitives (tables, badges, INR price formatter, offer comparison cards, forms) |
| `frontend/src/services/` | Missing | Axios client (`apiClient.ts`) + typed API modules (`catalogApi.ts`, `ordersApi.ts`, etc.) |
| `frontend/src/types/` | Missing | TypeScript interfaces matching Pydantic API schemas |
| `frontend/src/utils/` | Missing | Formatting helpers (INR currency, GST breakdown, date/IST formatting, role labels) |
| `.env.example` | Missing | Safe environment variable template (no real secrets) |

### 4.3 Layered Backend Responsibility (Keep Logic Out of Route Handlers)
Every backend request follows a strict 4-layer call chain:
1. **Router (`app/api/v1/*.py`):** Parses HTTP parameters, validates Pydantic payload, resolves authenticated user & role dependency, calls Service, returns response schema. **Zero SQL or business rules here.**
2. **Service (`app/services/*.py`):** Orchestrates business rules, coordinates transactions, enforces object ownership, computes totals/commissions, emits ledger entries.
3. **Repository (`app/repositories/*.py`):** Executes SQLAlchemy queries, deterministic row locking (`SELECT ... FOR UPDATE`), pagination, and joins.
4. **Model (`app/models/*.py`):** Declarative table definitions matching `supabase/migrations/*.sql`.

---

## 5. User Roles & Permission Model (RBAC)

GramaKart uses four primary roles stored in `user_roles` linked to `user_profiles` (`id` = `auth.users.id`). A single user account may hold multiple roles (for example, a registered seller can also browse and purchase as a customer).

| Role | Primary Workspace | Scope & Ownership Rules |
| :--- | :--- | :--- |
| **`customer`** | Storefront (`/`) | Public catalog read; read/write own profile, addresses, cart, orders, returns, and verified-purchase reviews. |
| **`seller`** | Seller & ERP Portal (`/seller/*`) | Read/write own `sellers` onboarding profile & private KYC docs; propose catalog products; manage own `seller_listings` (after seller approval); view **only own** warehouse inventory; create inbound ASNs; full access to **only own** ERP (`suppliers`, `raw_materials`, `bom_items`, `production_orders`) and AI forecasts/drafts; view **only own** order items and ledger/payouts. |
| **`warehouse_staff`** | Warehouse Console (`/warehouse/*`) | Scoped via `warehouse_staff_assignments` to **assigned warehouse(s) only**. Can view/receive inbound shipments, manage zones/bins, perform putaway/transfers/adjustments, execute pick tasks, pack & dispatch shipments, add tracking events, and inspect returned parcels. Cannot approve sellers, change listing prices, or modify commissions. |
| **`admin`** | Admin Portal (`/admin/*`) | Platform-wide governance: verify seller KYC & approve/suspend sellers; moderate `catalog_products` & `seller_listings`; configure `commission_rules`; create warehouses, assign staff, configure `warehouse_serviceability`; manage customers/orders/returns/refunds; trigger seller payouts and AI model retraining; view platform analytics. |

### Object-Level Authorization (Why Role Checks Alone Are Not Enough)
Checking `current_user.has_role("seller")` is only Step 1. Step 2 is **resource ownership verification** in the Service/Repository layer:
- Every seller query filters by `seller_id == current_seller.id` (derived from `current_user.id`, **never** accepted blindly from a request body or URL parameter without validation).
- Every warehouse query verifies `EXISTS (SELECT 1 FROM warehouse_staff_assignments WHERE user_id = current_user.id AND warehouse_id = :warehouse_id AND is_active = TRUE)` unless the user has the `admin` role.

---

## 6. Core Business Lifecycles & Architecture Decisions

### 6.1 Shared Catalog with Multi-Seller Offers (Zero Product Duplication)
In naive marketplaces, if 5 farmers sell "Erode Turmeric Powder 500g", the catalog gets 5 duplicate product cards. GramaKart prevents this using a **3-tier catalog hierarchy**:
1. **`catalog_products`** (canonical item: title, brand/GI tag, HSN code, GST rate, description, attributes, category). Moderated by Admin.
2. **`product_variants`** (canonical pack size/SKU under that product: e.g., `250g Pouch`, `500g Jar`, `1kg Pack`).
3. **`seller_listings`** (seller-specific commercial offer referencing `variant_id` + `seller_id`, carrying `mrp`, `selling_price`, `min_order_qty`, `max_order_qty`, and `approval_status`).

**Workflow to prevent duplicates:** When a seller wants to sell an item, the UI first calls `GET /api/v1/seller/catalog/search` to attach a new `seller_listings` offer to an existing `product_variants` row. Only if no matching canonical product exists does the seller submit a `catalog_products` proposal for Admin moderation.

### 6.2 Strict Seller Stock Isolation
Even when Seller A and Seller B both have `seller_listings` for the same `variant_id` stored inside the same warehouse (`TN-MDU-01`), **their stock is never pooled together**:
- Every `inventory_lots` and `inventory_balances` row includes `seller_id` as a mandatory, non-null foreign key.
- Composite foreign keys in PostgreSQL (`(lot_id, seller_id, variant_id, warehouse_id)`) physically prevent Seller A's balance row from referencing Seller B's lot.
- When a customer selects Seller A's offer in the cart, checkout allocates **only** from `inventory_balances` owned by Seller A.

### 6.3 Order Lifecycle & Multi-Seller / Multi-Warehouse Splitting

```mermaid
stateDiagram-v2
    [*] --> pending_payment: Checkout creates order & reserves stock
    pending_payment --> confirmed: Payment webhook / verify succeeds (commits reservations)
    pending_payment --> payment_failed: Payment fails or 15-min reservation TTL expires
    payment_failed --> [*]
    pending_payment --> cancelled: Customer cancels before paying (releases reservations)
    confirmed --> processing: Pick tasks generated per warehouse
    confirmed --> cancelled: Cancelled before dispatch (releases stock + initiates refund)
    processing --> partially_shipped: First warehouse dispatches its shipment
    processing --> shipped: Single warehouse (or all warehouses) dispatched
    partially_shipped --> shipped: Remaining warehouse shipments dispatched
    shipped --> delivered: All shipments marked delivered
    delivered --> refunded: Approved return inspected & full refund issued
```

**How one customer order supports multiple sellers and multiple warehouses:**
1. A customer puts Item X (from **Seller A**) and Item Y (from **Seller B**) into one `carts` session.
2. At `POST /api/v1/orders/checkout`, the backend creates **one `orders` header** and **two `order_items` rows** (one referencing Seller A's `listing_id`, one referencing Seller B's `listing_id`), preserving snapshots of price, MRP, GST rate, commission rate, and seller name.
3. For each `order_items` row, the Allocation Service queries `warehouse_serviceability` for the customer's delivery district (ordered by `priority ASC`). Suppose Seller A's stock is available in **Madurai Warehouse (`TN-MDU-01`)**, while Seller B's stock is only available in **Coimbatore Warehouse (`TN-CBE-01`)**.
4. The backend creates `stock_reservations` pointing to the exact `inventory_balances` rows in Madurai (for Item X) and Coimbatore (for Item Y).
5. Once payment is confirmed, the Fulfilment Service generates **one `pick_tasks` + `shipments` per warehouse** (`TN-MDU-01` and `TN-CBE-01`), linked via `shipment_items` back to the corresponding `order_item_id` and `lot_id`. The customer sees one Order (`GK-...`) containing two trackable Warehouse Shipments!

### 6.4 Stock Reservation, Transactional Checkout & Anti-Overselling Logic

Preventing overselling when two buyers click "Pay Now" on the last remaining jar simultaneously requires strict database locking and idempotency:

1. **Idempotency Check:** Client sends a UUID `Idempotency-Key` header on `POST /api/v1/orders/checkout`. PostgreSQL enforces `UNIQUE (customer_id, idempotency_key)` on `orders`. Retries return the existing order instead of double-reserving stock or double-charging.
2. **Server-Side Price Re-calculation:** The server completely ignores any prices in the browser request. It fetches live `seller_listings.selling_price`, `catalog_products.gst_rate`, `commission_rules`, and `warehouse_serviceability.base_shipping_fee` inside the transaction.
3. **Deterministic Row Locking (`FOR UPDATE`):**
   - Sort requested `(seller_id, variant_id)` pairs deterministically (by `variant_id, seller_id`).
   - Query eligible `inventory_balances` joined with `inventory_lots` and `warehouse_bins`:
     - `qty_on_hand - qty_reserved > 0`
     - `bin.is_pickable = TRUE`
     - `lot.qc_status = 'passed'` and `(lot.expiry_date IS NULL OR lot.expiry_date > CURRENT_DATE)`
   - Order candidate balances by warehouse priority (`warehouse_serviceability.priority ASC`), then **FEFO** (`lot.expiry_date ASC NULLS LAST`), then **FIFO** (`lot.created_at ASC`), and lock rows with `SELECT ... FOR UPDATE`.
   - Wait for locks cleanly or use a consistent lock order (`inventory_balances.id ASC` after selection if multi-row, or acquire in candidate order within a short transaction) so deadlocks do not occur.
4. **Atomic Reserve:**
   - Increment `inventory_balances.qty_reserved += allocated_qty` (PostgreSQL `CHECK (qty_reserved <= qty_on_hand)` acts as the final unbreakable safety net against negative available stock!).
   - Insert `stock_reservations` (`status = 'active'`, `expires_at = NOW() + INTERVAL '15 minutes'`).
   - Insert immutable `inventory_movements` row (`movement_type = 'reserve'`, `qty_on_hand_delta = 0`, `qty_reserved_delta = +allocated_qty`).
5. **Reservation Commit vs. Release:**
   - **Payment Succeeds (Webhook or Verification):** Inside an ACID transaction, mark `orders.status = 'confirmed'`, `stock_reservations.status = 'committed'`, `expires_at = NULL`, and generate `pick_tasks`.
   - **Payment Fails / Customer Cancels / 15-Minute TTL Expires:** A scheduled expiry sweep (or on-demand check + background job) locks expired `'active'` reservations (`expires_at < NOW()`), marks them `'expired'` (or `'released'`), decrements `inventory_balances.qty_reserved -= quantity`, appends `inventory_movements` (`movement_type = 'release_reservation'`), and marks `orders.status = 'payment_failed'`.

### 6.5 Warehouse Inventory Lifecycle

```mermaid
flowchart LR
    ASN["1. Seller Inbound ASN (submitted)"] --> Arrive["2. Dock Arrival & QC Inspection"]
    Arrive -- "Good Units" --> LotRecv["3. Create inventory_lots (passed) in Receiving Bin (inbound_receive)"]
    Arrive -- "Damaged Units" --> LotDmg["Quarantine Bin / Damaged Lot"]
    LotRecv --> Putaway["4. Putaway to Pickable Bin (putaway_out / putaway_in)"]
    Putaway --> Reserve["5. Checkout Reserve (reserve: qty_reserved +N)"]
    Reserve --> Pick["6. Warehouse Pick Task (status: picked)"]
    Pick --> Pack["7. Pack & Weigh Shipment"]
    Pack --> Dispatch["8. Dispatch (pick_dispatch: qty_on_hand -N, qty_reserved -N)"]
    Dispatch --> Return["9. Customer Return QC (restockable -> return_restock | damaged -> damage_writeoff)"]
```

Every transition that changes `qty_on_hand` or `qty_reserved` MUST write an immutable row to `inventory_movements` in the **same database transaction** as the update to `inventory_balances`. Direct SQL `UPDATE` without a ledger entry is forbidden by repository design.

### 6.6 Seller Settlement & Commission Logic
1. **Commission Determination at Checkout:** When `order_items` are created, the backend resolves the effective commission rate in specificity order:
   1. Active rule matching `(seller_id, category_id)`
   2. Active rule matching `(seller_id, NULL)`
   3. Active rule matching `(NULL, category_id)`
   4. `categories.default_commission_rate`
   The resolved `commission_rate_snapshot`, `commission_amount`, and `seller_net_amount` (`line_total - commission_amount`) are frozen on `order_items`.
2. **Ledger Entries Upon Delivery (`shipment` -> `delivered`):**
   - Insert `sale_credit` (`+line_total`) and `commission_debit` (`-commission_amount`) into `seller_ledger_entries` with `eligibility_status = 'held'` and `eligible_at = delivered_at + INTERVAL '7 days'` (return window).
3. **Return Window & Clawbacks:**
   - If a customer return is approved and refunded before payout, insert `return_clawback` (negative) and `commission_reversal` (positive, returning commission share) into `seller_ledger_entries`.
4. **Payout Batching:**
   - Once `NOW() >= eligible_at` and no open return exists for that `order_item_id`, entries transition to `eligibility_status = 'eligible'`.
   - Admin triggers `POST /api/v1/admin/settlements/payouts/run`, which groups eligible entries per seller into a `seller_payouts` record, links rows via `seller_payout_items` (preventing double-payout via `UNIQUE (ledger_entry_id)`), records a `payout_debit`, and marks settled entries as `'settled'`.

### 6.7 Rural Manufacturing ERP & Applied AI Pipeline
- **ERP Flow:** Seller records `suppliers` -> purchases `raw_materials` (`raw_material_purchases` + `raw_material_movements`) -> defines `bom_items` (e.g., 1.05 kg raw turmeric fingers + 1 pouch per 1 kg finished variant) -> creates & starts `production_orders` (atomically deducting raw materials) -> completes batch -> generates an `inbound_shipments` ASN to send finished stock to a GramaKart warehouse.
- **AI Stack (`pandas`, `NumPy`, `scikit-learn`, `joblib`):**
  - **Demand Forecasting:** Pulls historical `sales_history_daily` via `pandas`, builds lag/rolling-mean/day-of-week/district features using `NumPy`/`pandas`, trains/loads a `scikit-learn` `RandomForestRegressor` / `HistGradientBoostingRegressor` serialized with `joblib`, and outputs 7/14/30-day predictions with confidence intervals to `demand_forecasts`. (Includes a cold-start heuristic fallback when a new seller has `< 14` days of sales history!)
  - **Inventory Prediction:** Combines forecasted daily velocity with live warehouse `inventory_balances` (`qty_on_hand - qty_reserved`) and production/inbound lead time to calculate `estimated_days_to_stockout`, `stockout_risk_level`, and `recommended_production_qty`.
  - **AI Catalog Generation:** Uses `TfidfVectorizer` + cosine similarity / linear classifier trained on approved `catalog_products` + `categories` to suggest matching `category_id`, HSN code, GST slab, structured attributes, description template, and min/max market price band from seller keywords—helping rural sellers list accurately in seconds while avoiding duplicates.

---

## 7. Security Architecture

1. **JWT Verification on FastAPI:**
   - FastAPI verifies Supabase JWT signatures (`RS256` / `ES256` via Supabase JWKS endpoint `{SUPABASE_URL}/auth/v1/.well-known/jwks.json` cached in memory, or `HS256` with `SUPABASE_JWT_SECRET` for local Supabase CLI dev), validating `exp`, `iss`, and `aud = "authenticated"`.
2. **Private Seller Documents & Return Evidence:**
   - Bucket `seller-documents` in Supabase Storage is **private (`public = false`)**.
   - Sellers request a short-lived signed upload URL (`POST /api/v1/seller/documents/upload-url`), upload directly to Supabase Storage, and register metadata.
   - Downloads (`GET /api/v1/seller/documents/{document_id}/download-url`) verify ownership (`seller.user_id == current_user.id`) or `admin` role, then issue a 60-second signed URL.
3. **Row-Level Security (RLS) as Defense-in-Depth:**
   - Enable PostgreSQL RLS on all `public` tables. Even though FastAPI uses a privileged DB connection / service context for backend orchestration, enabling RLS ensures no accidental exposure via Supabase PostgREST (`anon` / `authenticated` keys).
4. **Payment Webhook Security & Deduplication:**
   - Verify gateway HMAC-SHA256 signature on raw request body before parsing JSON.
   - Insert `(provider, provider_event_id)` into `payment_webhook_events` (`UNIQUE` constraint). Duplicate webhook deliveries immediately return `200 OK (already processed)` without mutating orders or stock twice.
5. **Sensitive Data Handling:**
   - Bank account numbers in `sellers` are stored encrypted (`Fernet` / AES-GCM key from `FIELD_ENCRYPTION_KEY` env var), while only `bank_account_number_last4` is returned in API responses.
   - Environment variables hold all secrets; `.env` is strictly `.gitignore`d.

---

## 8. Supabase Configuration Guide (Beginner Checklist)

When setting up Supabase in Phase 2, configure the following components:

1. **Authentication:**
   - Enable **Email + Password** (and optionally Phone OTP for rural sellers/customers in Tamil Nadu).
   - Configure Site URL (`http://localhost:5173` for local dev) and Redirect URLs.
2. **Storage Buckets:**
   - `product-images`: **Public** read, backend/admin/seller-controlled uploads (`max 5 MB`, `image/jpeg`, `image/png`, `image/webp`).
   - `seller-documents`: **Private** (`public = false`), strictly accessed via backend-generated signed URLs (`max 10 MB`, `application/pdf`, `image/jpeg`, `image/png`).
   - `return-evidence`: **Private** (`public = false`), accessed via backend signed URLs for customer/admin/warehouse review.
   - `ai-models`: **Private** (`public = false`), stores versioned `.joblib` model artifacts uploaded by admin retraining jobs.
3. **Database & Migrations:**
   - All schema changes live in `supabase/migrations/NNNN_<description>.sql`.
   - Apply via `supabase db push` or `supabase migration up` (local Docker stack) / Supabase SQL Editor when prototyping.
4. **Required Environment Variables (`.env.example` — NEVER commit real secrets):**

| Variable | Location | Purpose |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Frontend | Backend base URL (e.g., `http://localhost:8000/api/v1`) |
| `VITE_SUPABASE_URL` | Frontend | Public Supabase project URL (`https://<project-ref>.supabase.co`) |
| `VITE_SUPABASE_ANON_KEY` | Frontend | Public Supabase anon key (safe for browser; used only for Supabase Auth login) |
| `DATABASE_URL` | Backend only | Direct/pooled PostgreSQL connection string (`postgresql+psycopg://...`) |
| `SUPABASE_URL` | Backend only | Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Backend only | Privileged key for Storage signed URLs — **NEVER expose to frontend** |
| `SUPABASE_JWT_SECRET` | Backend only | Optional HS256 fallback for local Supabase CLI; production uses JWKS |
| `FIELD_ENCRYPTION_KEY` | Backend only | Symmetric key for encrypting seller bank account numbers |
| `PAYMENT_WEBHOOK_SECRET` | Backend only | HMAC secret for verifying payment gateway webhooks |
| `CORS_ORIGINS` | Backend only | Allowed frontend origins (e.g., `http://localhost:5173`) |

---

## 9. Tamil Nadu Launch & Pan-India Expansion Strategy

GramaKart launches in **Tamil Nadu** first (e.g., hub warehouses in **Madurai `TN-MDU-01`**, **Coimbatore `TN-CBE-01`**, and **Chennai `TN-CHN-01`**) while avoiding any Tamil-Nadu-only hardcoding:

1. **Normalized Geography Hierarchy:** `states` -> `districts` -> `pincodes` supports all Indian states and 6-digit pincodes (`^[1-9][0-9]{5}$`). Launch activation is controlled by data flags (`states.is_launch_active`, `pincodes.is_serviceable`), not code changes.
2. **District-to-Warehouse Routing Table:** `warehouse_serviceability` maps any `district_id` to ranked fulfilling `warehouse_id`s (`priority = 1, 2, ...`). Expanding into Kerala or Karnataka only requires adding a new `warehouses` record (e.g., `KA-BLR-01`) and inserting `warehouse_serviceability` rows.
3. **GST Compliance Built-In:** `states.gst_state_code` (`33` for Tamil Nadu) and `catalog_products.hsn_code` + `gst_rate` already support intra-state (CGST+SGST) vs. inter-state (IGST) tax reporting once sellers and buyers span multiple states.
4. **Localization Readiness:** `user_profiles.preferred_language` supports `'en'`, `'ta'` (Tamil), and `'hi'` so rural Tamil Nadu manufacturers can use Tamil UI labels in future iterations without schema migrations.
