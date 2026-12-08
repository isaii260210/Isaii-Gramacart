# GramaKart — Phased Development Roadmap & Testing Plan

> **Purpose of this document:** Break the build of **GramaKart** into clear, beginner-friendly milestones with explicit test gates so every layer (Database -> Backend API -> Frontend UI -> AI) works reliably before moving to the next phase.

---

## 1. Current Workspace Baseline vs. Target Setup

During Phase 1 inspection, `d:\isaii` was verified to contain **no pre-existing application source files** (only `docs/` created in Phase 1). Therefore, Phase 2 begins by initializing the clean modular monolith workspace:

- `supabase/migrations/` (authoritative PostgreSQL schema)
- `backend/` (FastAPI + SQLAlchemy + Pydantic + Pytest + Python AI engine)
- `frontend/` (React + TypeScript + Vite + Tailwind CSS + React Router + Axios + Recharts + Lucide React)

---

## 2. Phase-by-Phase Build Plan

### Phase 1: Architecture & Planning (Current — Awaiting Approval)
- [x] Inspect workspace (`d:\isaii`).
- [x] Author [architecture.md](file:///d:/isaii/docs/architecture.md), [database-schema.md](file:///d:/isaii/docs/database-schema.md), [api-specification.md](file:///d:/isaii/docs/api-specification.md), and [development-roadmap.md](file:///d:/isaii/docs/development-roadmap.md).
- [ ] User reviews documentation and approves transition to Phase 2.

---

### Phase 2: Foundation, Database Migrations & Auth/RBAC Skeleton
**Goal:** Stand up the PostgreSQL schema in Supabase, bootstrap FastAPI with JWT verification, and boot the 4-layout React shell.

**Tasks:**
1. **Repository & Env Scaffolding:**
   - Initialize Git, `.gitignore`, and `.env.example` (never committing real credentials).
   - Verify Python virtual environment compatibility (see Section 4 on `Python 3.14.6` scientific wheels).
2. **Supabase SQL Migrations (`0001`–`0010`):**
   - Implement migrations in the exact dependency order documented in [database-schema.md](file:///d:/isaii/docs/database-schema.md#L483-L505).
   - Add Tamil Nadu launch seed script (`states`: Tamil Nadu GST code `33`; major TN districts: Chennai, Coimbatore, Madurai, Erode, Tiruchirappalli, Salem, Tirunelveli; sample pincodes; 3 central hubs: `TN-CHN-01`, `TN-CBE-01`, `TN-MDU-01`; baseline categories & HSN/GST slabs).
   - Create Supabase Storage buckets (`product-images`, private `seller-documents`, private `return-evidence`, private `ai-models`).
3. **Backend Core (`backend/app/core/` & `models/`):**
   - SQLAlchemy 2.x models matching every migration table 1:1.
   - Database session dependency, structured error handler, Supabase JWT verifier (`JWKS` / `HS256` dev), and RBAC/warehouse-assignment dependencies.
   - Endpoints: `GET /api/v1/health`, `POST /api/v1/auth/register-profile`, `GET /api/v1/auth/me`, `/api/v1/users/me*`, `/api/v1/geography/*`.
4. **Frontend Shell (`frontend/`):**
   - Bootstrap Vite + React + TypeScript + Tailwind CSS + React Router + Axios + Lucide React.
   - Configure centralized `apiClient.ts` (attaches Supabase JWT, normalizes API error envelope).
   - Implement `CustomerLayout`, `SellerLayout`, `WarehouseLayout`, `AdminLayout`, and role-protected route guards.

**Exit Criteria:**
- All SQL migrations apply cleanly on Supabase PostgreSQL with zero forward-reference errors.
- Authenticated user can log in via Supabase Auth, load `/api/v1/auth/me`, and land on the matching layout.

---

### Phase 3: Seller Onboarding, Shared Catalog & Customer Storefront
**Goal:** Enable rural sellers to submit private KYC documents, admins to approve them, shared catalog offers to go live without duplicates, and buyers to compare offers.

**Tasks:**
1. **Seller KYC & Approval:**
   - Backend + UI for `POST /api/v1/seller/onboarding`, private signed upload/download URLs (`seller-documents`), and submission (`POST /api/v1/seller/onboarding/submit`).
   - Admin verification queue (`/admin/sellers`) to verify documents and approve/reject sellers (automatically activating `'seller'` in `user_roles`).
2. **Shared Catalog & Multi-Seller Offers:**
   - Seller "search existing catalog first" (`GET /api/v1/seller/catalog/search`) before proposing new products (`POST /api/v1/seller/catalog/proposals`).
   - Seller listing creation (`POST /api/v1/seller/listings`) referencing shared `variant_id`.
   - Admin moderation queues for `catalog_products`, `seller_listings`, and `commission_rules`.
3. **Customer Storefront:**
   - Browse, search (`pg_trgm` fuzzy match), filter by category/Tamil Nadu origin district/price/pincode serviceability.
   - Product Detail Page showing one canonical product with variant selector and side-by-side **Seller Offer Comparison** table (price, MRP savings, seller district, delivery ETA, stock status).

**Exit Criteria:**
- Two sellers can list different prices for the exact same `product_variants` row without duplicating `catalog_products`.
- Private `seller-documents` files cannot be fetched without an authenticated owner or admin signed URL.

---

### Phase 4: Central Warehouse Operations & Strict Stock Isolation
**Goal:** Put platform-fulfilled inventory on solid rails before accepting customer money.

**Tasks:**
1. **Warehouse Setup (Admin + Warehouse Staff):**
   - Manage `warehouses`, `warehouse_zones` (receiving, storage, cold_storage, quarantine, packing, dispatch), `warehouse_bins`, `warehouse_staff_assignments`, and `warehouse_serviceability`.
2. **Inbound Stock Lifecycle:**
   - Seller creates ASN (`POST /api/v1/seller/inbound-shipments`) and dispatches goods to a GramaKart hub.
   - Warehouse staff marks arrival, inspects goods (`received_good_qty` vs `received_damaged_qty`), creates traceable `inventory_lots`, records `inventory_balances` in receiving/quarantine bins, and appends `inbound_receive` rows to `inventory_movements`.
   - Warehouse staff executes putaway (`putaway_out` / `putaway_in`) to pickable bins, bin-to-bin transfers, and audited cycle-count adjustments.
3. **Seller Inventory Visibility:**
   - Seller dashboard shows real-time `qty_on_hand`, `qty_reserved`, and `available_qty` per warehouse and lot—strictly filtered to `current_seller.id`.

**Exit Criteria:**
- Every inventory change emits a balanced `inventory_movements` ledger row.
- Attempting to adjust stock below `qty_reserved` or mix Seller A's balance with Seller B's lot fails at both service and PostgreSQL constraint levels.

---

### Phase 5: Cart, Transactional Checkout, Reservations, Payments & Fulfilment
**Goal:** Implement rock-solid multi-seller, multi-warehouse checkout and warehouse dispatch.

**Tasks:**
1. **Cart & Server-Side Pricing:**
   - Cart CRUD (`/api/v1/cart*`) fetching live `seller_listings` prices and stock availability.
2. **Atomic Checkout & Stock Reservation:**
   - `POST /api/v1/orders/checkout` with `Idempotency-Key`, deterministic `SELECT ... FOR UPDATE` row locking across `inventory_balances` (FEFO/FIFO + district warehouse priority), 15-minute `stock_reservations`, GST & commission snapshots in `order_items`, and multi-seller order creation.
   - Background/on-demand sweep releasing expired unpaid reservations (`expires_at < NOW()`).
3. **Payment Confirmation & Webhook Deduplication:**
   - Payment confirmation endpoint + HMAC-verified webhook handler backed by `payment_webhook_events` unique constraint.
   - Sandbox UPI/card mock adapter for seamless hackathon demonstration + Razorpay-compatible signature structure.
4. **Warehouse Pick, Pack, Dispatch & Multi-Warehouse Tracking:**
   - Auto-create one `pick_tasks` per warehouse per confirmed order -> staff claims & picks specific bins/lots -> packs `shipments` -> dispatches with AWB (`pick_dispatch` deducts `qty_on_hand` and `qty_reserved`).
   - Customer order history & shipment tracking timeline showing split warehouse parcels cleanly.

**Exit Criteria:**
- Concurrent checkout test on the last 1 unit in stock lets **only 1 buyer succeed** and cleanly returns `409 INSUFFICIENT_STOCK` to the second.
- Replaying the same checkout `Idempotency-Key` or payment webhook event causes zero duplicate orders, charges, or stock mutations.

---

### Phase 6: Returns, Refunds, Seller Settlements & Admin Analytics
**Goal:** Close the commercial financial loop cleanly.

**Tasks:**
1. **Verified Reviews & Returns:**
   - Customer submits verified review or return request (uploading evidence to private `return-evidence` bucket).
   - Admin approves/rejects return -> Warehouse receives & inspects (`restockable` vs `damaged_writeoff`) -> Admin issues refund.
2. **Seller Ledger & Payouts:**
   - Marking shipment `delivered` posts `sale_credit` + `commission_debit` (`held`, eligible after 7 days).
   - Refunds post `return_clawback` + `commission_reversal`.
   - Admin runs payout batch (`POST /api/v1/admin/settlements/payouts/run`) and records UTR.
3. **Admin Analytics Dashboard:**
   - Recharts visualizations powered by `GET /api/v1/admin/analytics/overview` (GMV, district distribution across Tamil Nadu, fulfilment SLA, seller funnel).

**Exit Criteria:**
- Ledger entries sum accurately to seller payouts; `seller_payout_items` prevents double settlement of any ledger entry.

---

### Phase 7: Rural Manufacturing ERP & Applied AI Copilot
**Goal:** Empower rural manufacturers to plan production from raw materials and forecast demand with `scikit-learn`.

**Tasks:**
1. **Manufacturing ERP (`/seller/erp/*`):**
   - Suppliers, Raw Materials (reorder alerts), Supplier Purchases (`raw_material_movements`), Bill of Materials (`bom_items`), and Production Orders (`start` atomically deducts raw materials per BOM + wastage; `complete` optionally creates a draft warehouse ASN).
2. **AI Engine (`backend/app/ai/`):**
   - `sales_history_daily` aggregator job/service from confirmed `order_items`.
   - **Demand Forecasting (`demand_forecaster.py`):** `pandas` lag/rolling/calendar features + `scikit-learn` regressor saved via `joblib` (plus moving-average cold-start fallback for new SKUs).
   - **Inventory Prediction (`inventory_predictor.py`):** Computes days-to-stockout, risk tier (`low`/`medium`/`high`/`critical`), and recommended restock/production quantities linked directly to "Create Production Order" CTA in the UI.
   - **AI Catalog Generator (`catalog_generator.py`):** `TfidfVectorizer` + category classifier + price-band estimator suggesting structured titles, HSN codes, attributes, and matching existing products to avoid duplicates.
   - Render interactive Recharts demand curves and inventory risk cards on the Seller dashboard.

**Exit Criteria:**
- Training and inference run cleanly via `scikit-learn` + `joblib` with reproducible metrics stored in `ai_model_artifacts`.
- Starting a production order with insufficient raw materials fails cleanly with `400 RAW_MATERIAL_SHORTAGE`.

---

### Phase 8: Hardening, Full Test Run & Hackathon Demo Prep
**Goal:** Validate everything end-to-end before presentation.

**Tasks:**
1. Run full `pytest` suite across unit & integration suites.
2. Run TypeScript typecheck (`tsc --noEmit`) and production build (`vite build`).
3. Verify zero exposed secrets (`SUPABASE_SERVICE_ROLE_KEY` absent from `frontend/`).
4. Execute end-to-end Tamil Nadu demo scenario (Cauvery Spice Collective produces turmeric batch in ERP -> sends ASN to Madurai warehouse -> Admin approves -> Buyer in Chennai checks out multi-seller cart -> Two warehouses dispatch -> AI forecasts next 30 days demand).

---

## 3. Mandatory Automated Test Matrix (`Pytest`)

Every rule in Section 8 of the project specification must have automated tests before hackathon submission:

| Test Suite | Critical Assertions Verified |
| :--- | :--- |
| `test_auth_and_rbac.py` | Invalid/expired JWT returns `401`; customer hitting `/admin/*` or `/warehouse/*` returns `403`; warehouse staff cannot access an unassigned `warehouse_id`; seller A cannot view/edit seller B's listings, ERP data, or private KYC signed URLs. |
| `test_catalog_uniqueness.py` | Two sellers attach offers to the same `product_variants` row; `catalog_products` count remains `1`; customer detail endpoint returns both offers sorted cleanly. |
| `test_inventory_invariants.py` | Negative `qty_on_hand` or `qty_reserved > qty_on_hand` raises error and rolls back; every balance mutation creates a matching `inventory_movements` row; Seller A stock is never allocated to Seller B's listing order. |
| `test_checkout_concurrency.py` | Simulated concurrent checkout on the last `1` unit succeeds for exactly 1 request and returns `409 INSUFFICIENT_STOCK` for the second; browser-injected `unit_price` or `total_amount` fields are rejected/ignored. |
| `test_idempotency_and_webhooks.py` | Replaying `Idempotency-Key` on checkout returns original order without double-reserving; replaying `payment_webhook_events` returns `200` without double-confirming or double-deducting. |
| `test_reservation_expiry.py` | Expired unpaid `stock_reservations` release `qty_reserved` back to available stock and mark order `payment_failed`. |
| `test_settlements_and_returns.py` | Commission snapshot matches rule priority; return clawback reduces seller payout; double payout of a ledger entry is blocked by `seller_payout_items`. |
| `test_erp_and_ai.py` | Production start deducts BOM raw materials atomically and blocks shortages; AI demand forecast & catalog generator return valid schemas for both trained data and cold-start SKUs. |

---

## 4. Environment & Tooling Notes Observed During Inspection

- **Local Toolchain Versions Observed:** `Python 3.14.6`, `Node.js v25.2.1`, `npm 11.6.2`, `Git 2.54.0`.
- **Important Beginner Tip (Python 3.14 Wheel Compatibility):** Scientific Python libraries (`pandas`, `NumPy`, `scikit-learn`) and `pydantic-core` rely on compiled C/Rust wheels on Windows. When initializing `backend/.venv` in Phase 2, verify that pre-built `cp314` wheels install cleanly from PyPI; if any package lacks a `cp314` wheel on Windows without Visual Studio Build Tools, creating the backend virtual environment with **Python 3.12 or 3.13** avoids local C++ compilation errors.
- **No External Paid AI APIs Required:** Because `scikit-learn`, `pandas`, `NumPy`, and `joblib` run locally inside the Python backend, all forecasting, stockout prediction, and catalog assistance work offline and deterministically without third-party LLM API keys.
