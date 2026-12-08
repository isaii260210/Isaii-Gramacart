# GramaKart — REST API Specification (`/api/v1`)

> **API Discipline:** Every endpoint below maps strictly to documented tables and columns in [database-schema.md](file:///d:/isaii/docs/database-schema.md). Route handlers remain thin: they validate inputs via Pydantic, verify authentication/roles, delegate to a Service, and return typed response schemas.

---

## 1. Global API Conventions

### 1.1 Base Path, Versioning & Authentication
- **Base Prefix:** `/api/v1`
- **Transport:** JSON over HTTPS (`Content-Type: application/json`)
- **Authentication Header:** `Authorization: Bearer <supabase_access_token>`
  - FastAPI verifies the Supabase JWT signature, expiry (`exp`), issuer (`iss`), and audience (`authenticated`).
  - Public endpoints (such as browsing approved catalog products or checking pincode serviceability) do not require a token.

### 1.2 Standard Pagination Envelope
All list endpoints accept `?page=1&page_size=20` (default `20`, max `100`) and return:

```json
{
  "items": [],
  "total": 42,
  "page": 1,
  "page_size": 20,
  "total_pages": 3
}
```

### 1.3 Standard Error Envelope & Meaningful Status Codes
Every error returns a consistent, beginner- and UI-friendly JSON envelope:

```json
{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Only 2 units available for Erode Turmeric Powder (500g Jar) from Cauvery FPO.",
    "details": [
      {
        "field": "listing_id",
        "value": "7b2a9d22-...",
        "available_qty": 2,
        "requested_qty": 5
      }
    ],
    "request_id": "req_9f8e7d6c5b"
  }
}
```

| HTTP Status | Meaning in GramaKart | Common `error.code` Examples |
| :--- | :--- | :--- |
| `400` | Business-rule violation or invalid state transition | `INVALID_STATE_TRANSITION`, `SELLER_NOT_APPROVED`, `RAW_MATERIAL_SHORTAGE` |
| `401` | Missing, expired, or invalid Supabase JWT | `AUTH_TOKEN_MISSING`, `AUTH_TOKEN_INVALID` |
| `403` | Authenticated user lacks required role or resource ownership | `FORBIDDEN_ROLE`, `WAREHOUSE_ACCESS_DENIED`, `RESOURCE_OWNERSHIP_DENIED` |
| `404` | Resource does not exist (or hidden due to tenant isolation) | `NOT_FOUND` |
| `409` | Concurrency conflict, duplicate record, or insufficient stock | `INSUFFICIENT_STOCK`, `DUPLICATE_CHECKOUT`, `DUPLICATE_LISTING` |
| `422` | Pydantic schema or field validation failure | `VALIDATION_ERROR` |
| `500` | Unexpected server failure | `INTERNAL_SERVER_ERROR` |

### 1.4 Idempotency & Security Rules
- **No Client-Supplied Prices:** Checkout and cart endpoints NEVER accept `unit_price`, `gst_rate`, `commission_rate`, or `total_amount` from the browser. All totals are computed server-side from `seller_listings`, `catalog_products`, `commission_rules`, and `warehouse_serviceability`.
- **Checkout Idempotency:** `POST /api/v1/orders/checkout` requires an `Idempotency-Key` header (UUID generated per checkout attempt). Duplicate requests with the same key return the already-created order instead of reserving stock or charging twice.
- **Webhook Signature + Replay Safety:** `POST /api/v1/payments/webhooks/{provider}` validates the gateway HMAC signature and deduplicates via `payment_webhook_events(provider, provider_event_id)`.

---

## 2. Endpoint Summary Matrix by Role

| Prefix | Permitted Roles | Scope |
| :--- | :--- | :--- |
| `/api/v1/health` | Public | Liveness & PostgreSQL connectivity |
| `/api/v1/geography/*` | Public | States, districts, pincode serviceability |
| `/api/v1/catalog/*` | Public (Reviews `POST`: `customer`) | Shared catalog browse, offer comparison, verified reviews |
| `/api/v1/auth/*`, `/api/v1/users/*` | Any authenticated user | Profile bootstrap, language, delivery addresses |
| `/api/v1/cart/*`, `/api/v1/orders/*`, `/api/v1/returns/*` | `customer` | Cart, transactional checkout, tracking, returns |
| `/api/v1/payments/*` | `customer` (confirm) / Gateway (webhook) | Payment confirmation & signed webhooks |
| `/api/v1/seller/*` | Any auth user for onboarding; `seller` (approved) for ops | Onboarding, KYC docs, listings, inventory, ASNs, orders, settlements, ERP, AI |
| `/api/v1/warehouse/*` | `warehouse_staff` (assigned warehouse) or `admin` | Inbound QC, putaway, transfers, picking, packing, dispatch, return inspection |
| `/api/v1/admin/*` | `admin` | Seller KYC approval, catalog/listing moderation, commissions, warehouses, payouts, analytics |

---

## 3. Detailed Endpoint Specifications

### 3.1 System & Health
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Public | Checks FastAPI process and runs `SELECT 1` against PostgreSQL |

---

### 3.2 Authentication, User Profile & Addresses
| Method | Path | Roles | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register-profile` | Authenticated | Creates `user_profiles` row (linked to JWT `sub` -> `auth.users.id`) and assigns default `customer` role in `user_roles` |
| `GET` | `/api/v1/auth/me` | Authenticated | Returns profile, active roles, linked `seller_id` + `onboarding_status` (if any), and assigned `warehouse_ids` (if warehouse staff) |
| `PATCH` | `/api/v1/users/me` | Authenticated | Updates `full_name`, `phone`, `preferred_language` (`en`, `ta`, `hi`) |
| `GET` | `/api/v1/users/me/addresses` | Authenticated | Lists saved `user_addresses` with district/state/serviceability details |
| `POST` | `/api/v1/users/me/addresses` | Authenticated | Creates address linked to `pincode_id` (validates pincode exists); handles `is_default` atomically |
| `PATCH` | `/api/v1/users/me/addresses/{address_id}` | Authenticated (Owner) | Updates own delivery address |
| `DELETE` | `/api/v1/users/me/addresses/{address_id}` | Authenticated (Owner) | Deletes own delivery address |

**Sample Response (`GET /api/v1/auth/me`):**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "full_name": "Kavitha Sundaram",
  "email": "kavitha@example.in",
  "phone": "+919876543210",
  "preferred_language": "ta",
  "roles": ["customer", "seller"],
  "seller": {
    "id": "b14a7c82-...",
    "business_name": "Erode Cauvery Spice Collective",
    "onboarding_status": "approved"
  },
  "assigned_warehouse_ids": []
}
```

---

### 3.3 Geography (Tamil Nadu & India Expansion)
| Method | Path | Roles | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/geography/states` | Public | Lists Indian states (`?launch_active_only=true` returns Tamil Nadu at launch) |
| `GET` | `/api/v1/geography/districts` | Public | Lists districts filtered by `?state_id=<uuid>` |
| `GET` | `/api/v1/geography/pincodes/{code}` | Public | Validates 6-digit pincode, returns district, state, `is_serviceable`, primary warehouse SLA (`estimated_delivery_days`, `base_shipping_fee`) |

---

### 3.4 Customer Catalog, Search & Offer Comparison
| Method | Path | Roles | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/catalog/categories` | Public | Returns active category hierarchy |
| `GET` | `/api/v1/catalog/products` | Public | Search & filter canonical `catalog_products` (`q`, `category_id`, `district_id`, `min_price`, `max_price`, `in_stock_only`, `pincode`, `sort=relevance|price_asc|price_desc|rating`). Aggregates lowest active offer price and total available stock without duplicating products |
| `GET` | `/api/v1/catalog/products/{product_id_or_slug}` | Public | Returns canonical product info, `product_variants`, and **all approved `seller_listings` per variant** with each seller's `selling_price`, `mrp`, seller name/district, rating, and live available qty (`SUM(qty_on_hand - qty_reserved)` across serviceable warehouses) |
| `GET` | `/api/v1/catalog/products/{product_id}/reviews` | Public | Paginated visible `product_reviews` |
| `POST` | `/api/v1/catalog/products/{product_id}/reviews` | `customer` | Creates review for a delivered `order_item_id` owned by current customer (`UNIQUE` per `order_item_id`) |

**Sample Response Snippet (`GET /api/v1/catalog/products/{slug}` — Offer Comparison):**
```json
{
  "id": "cat-prod-uuid",
  "title": "Erode GI Certified Organic Turmeric Powder",
  "brand_or_gi_tag": "Erode Turmeric GI",
  "hsn_code": "09103030",
  "gst_rate": "5.00",
  "variants": [
    {
      "id": "var-500g-uuid",
      "sku_code": "GK-SPICE-TURM-500G",
      "variant_label": "500g Glass Jar",
      "offers": [
        {
          "listing_id": "list-seller-a-uuid",
          "seller_id": "seller-a-uuid",
          "seller_name": "Erode Cauvery Spice Collective",
          "seller_district": "Erode",
          "mrp": "280.00",
          "selling_price": "225.00",
          "available_qty": 44,
          "estimated_delivery_days": 2
        },
        {
          "listing_id": "list-seller-b-uuid",
          "seller_id": "seller-b-uuid",
          "seller_name": "Kongu Natural Farms FPO",
          "seller_district": "Tiruppur",
          "mrp": "280.00",
          "selling_price": "238.00",
          "available_qty": 18,
          "estimated_delivery_days": 2
        }
      ]
    }
  ]
}
```

---

### 3.5 Customer Cart, Checkout, Order History & Tracking
| Method | Path | Roles | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/cart` | `customer` | Returns current cart items joined with live `seller_listings` prices, GST, and live stock availability warnings |
| `POST` | `/api/v1/cart/items` | `customer` | Adds `{ "listing_id": "uuid", "quantity": 2 }`; validates listing is `approved` + `is_active` and respects `min_order_qty`/`max_order_qty` |
| `PATCH` | `/api/v1/cart/items/{cart_item_id}` | `customer` | Updates quantity (or removes if `0`) |
| `DELETE` | `/api/v1/cart/items/{cart_item_id}` | `customer` | Removes item from cart |
| `DELETE` | `/api/v1/cart` | `customer` | Clears cart |
| `POST` | `/api/v1/orders/checkout` | `customer` | **Transactional Checkout.** Requires `Idempotency-Key` header. Body: `{ "address_id": "uuid", "payment_provider": "razorpay" }`. Locks `inventory_balances` via `FOR UPDATE`, verifies stock per seller/variant, reserves stock (`stock_reservations` + `inventory_movements`), freezes prices/GST/commissions into `orders` + `order_items`, creates `payments` record |
| `GET` | `/api/v1/orders` | `customer` | Paginated order history for logged-in customer (`?status=...`) |
| `GET` | `/api/v1/orders/{order_id}` | `customer` | Full order detail: multi-seller `order_items`, multi-warehouse `shipments`, payment status, order status history |
| `POST` | `/api/v1/orders/{order_id}/cancel` | `customer` | Cancels order only if no shipment has reached `dispatched`; releases `stock_reservations` atomically and initiates refund if paid |
| `GET` | `/api/v1/orders/{order_id}/shipments/{shipment_id}/tracking` | `customer` | Returns `shipment_tracking_events` timeline for a specific warehouse shipment |

**Checkout Request & Response (`POST /api/v1/orders/checkout`):**
```json
// Header: Idempotency-Key: 9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d
// Request Body:
{
  "address_id": "addr-uuid",
  "payment_provider": "upi_mock"
}
```
```json
// 201 Created Response:
{
  "order_id": "ord-uuid",
  "order_number": "GK-20261206-000123",
  "status": "pending_payment",
  "payment_status": "pending",
  "subtotal_amount": "675.00",
  "tax_amount": "33.75",
  "shipping_amount": "40.00",
  "total_amount": "748.75",
  "currency": "INR",
  "reservation_expires_at": "2026-12-06T13:45:00Z",
  "payment": {
    "payment_id": "pay-uuid",
    "payment_provider": "upi_mock",
    "provider_order_id": "mock_ord_123"
  }
}
```

---

### 3.6 Payments & Webhooks
| Method | Path | Roles | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/payments/{order_id}/confirm` | `customer` | Verifies client-side payment completion signature (or sandbox confirmation) inside an atomic transaction; marks payment `captured`, order `confirmed`, commits `stock_reservations`, clears cart, generates `pick_tasks` |
| `POST` | `/api/v1/payments/webhooks/{provider}` | Gateway (HMAC Verified) | Verifies `X-Webhook-Signature`, inserts `payment_webhook_events` (`UNIQUE (provider, provider_event_id)`), and idempotently settles payment capture or payment failure (releasing stock reservations on failure) |

---

### 3.7 Customer Returns
| Method | Path | Roles | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/returns` | `customer` | Lists customer's `return_requests` |
| `POST` | `/api/v1/returns` | `customer` | Submits return request for delivered `order_item_id`(s) within return window (`7` days). Body includes `order_id`, `reason_category`, `customer_notes`, `items: [{ order_item_id, quantity }]`, `evidence_image_paths` |
| `GET` | `/api/v1/returns/{return_id}` | `customer` | Views return status, warehouse inspection outcome, and refund status |
| `POST` | `/api/v1/returns/evidence-upload-url` | `customer` | Generates short-lived signed upload URL in private `return-evidence` bucket |

---

### 3.8 Seller Portal (Onboarding, Listings, Inventory, Inbound ASNs, Orders, Settlements)
*(Onboarding endpoints permit any authenticated user without an existing approved seller profile; operational endpoints require `seller` role AND `sellers.onboarding_status == 'approved'`.)*

| Method | Path | Roles | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/seller/onboarding` | Authenticated | Creates or updates seller draft profile (`business_name`, `legal_name`, `seller_type`, `gstin`, `pan_number`, `udyam_registration_no`, `fssai_license_no`, bank details, `origin_address`, `origin_pincode_id`) |
| `GET` | `/api/v1/seller/onboarding/status` | Authenticated (Seller owner) | Returns `onboarding_status`, `rejection_reason`, uploaded `seller_documents`, and `seller_status_history` |
| `POST` | `/api/v1/seller/documents/upload-url` | Authenticated (Seller owner) | Issues 120-second signed upload URL in **private** `seller-documents` bucket (`{ document_type, filename, mime_type, file_size_bytes }`) |
| `POST` | `/api/v1/seller/documents` | Authenticated (Seller owner) | Registers uploaded private document in `seller_documents` |
| `GET` | `/api/v1/seller/documents/{document_id}/download-url` | Seller Owner or `admin` | Issues 60-second signed read URL after verifying ownership or admin role |
| `POST` | `/api/v1/seller/onboarding/submit` | Authenticated (Seller owner) | Validates required KYC docs (`pan_card`, `bank_cancelled_cheque`, plus `gst_certificate` if GSTIN provided) and sets `onboarding_status = 'submitted'` |
| `GET` | `/api/v1/seller/catalog/search` | Approved `seller` | Searches existing `catalog_products` + `product_variants` so sellers attach offers instead of creating duplicates |
| `POST` | `/api/v1/seller/catalog/proposals` | Approved `seller` | Proposes a new `catalog_product` + initial `product_variants` when not found in shared catalog (`moderation_status = 'pending'`) |
| `GET` | `/api/v1/seller/listings` | Approved `seller` | Lists only current seller's `seller_listings` |
| `POST` | `/api/v1/seller/listings` | Approved `seller` | Creates an offer on an existing `variant_id` (`mrp`, `selling_price`, `min_order_qty`, `max_order_qty`); starts in `pending` admin approval |
| `PATCH` | `/api/v1/seller/listings/{listing_id}` | Approved `seller` (Owner) | Updates price/MRP/order limits or toggles `is_active` |
| `GET` | `/api/v1/seller/inventory` | Approved `seller` | Read-only stock breakdown owned **exclusively** by current seller (`warehouse`, `bin`, `lot`, `qc_status`, `qty_on_hand`, `qty_reserved`, `available_qty`) |
| `GET` | `/api/v1/seller/inbound-shipments` | Approved `seller` | Lists seller's `inbound_shipments` to GramaKart warehouses |
| `POST` | `/api/v1/seller/inbound-shipments` | Approved `seller` | Creates ASN (`warehouse_id`, `expected_arrival_date`, `carrier_name`, `items: [{ variant_id, production_order_id?, seller_batch_code, expiry_date, expected_qty }]`) |
| `POST` | `/api/v1/seller/inbound-shipments/{inbound_id}/submit` | Approved `seller` (Owner) | Submits draft ASN (`submitted` / `in_transit`) for warehouse receiving dock |
| `GET` | `/api/v1/seller/orders` | Approved `seller` | Lists `order_items` sold by current seller with fulfilment & shipment status (buyer street/phone PII masked) |
| `GET` | `/api/v1/seller/settlements/ledger` | Approved `seller` | Lists `seller_ledger_entries` + summary (`held_amount`, `eligible_amount`, `settled_amount`) |
| `GET` | `/api/v1/seller/settlements/payouts` | Approved `seller` | Lists `seller_payouts` with bank UTR references |

---

### 3.9 Seller Manufacturing ERP (`/api/v1/seller/erp`)
*(All queries strictly enforce `seller_id == current_seller.id`.)*

| Method | Path | Roles | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/seller/erp/suppliers` | Approved `seller` | Lists seller's `suppliers` |
| `POST` | `/api/v1/seller/erp/suppliers` | Approved `seller` | Creates a raw material supplier |
| `PATCH` | `/api/v1/seller/erp/suppliers/{supplier_id}` | Approved `seller` (Owner) | Updates supplier details |
| `GET` | `/api/v1/seller/erp/raw-materials` | Approved `seller` | Lists `raw_materials` with `qty_on_hand`, `reorder_level`, and low-stock alert flag |
| `POST` | `/api/v1/seller/erp/raw-materials` | Approved `seller` | Creates raw material SKU |
| `PATCH` | `/api/v1/seller/erp/raw-materials/{material_id}` | Approved `seller` (Owner) | Updates reorder level / name / primary supplier |
| `POST` | `/api/v1/seller/erp/raw-materials/{material_id}/purchases` | Approved `seller` (Owner) | Records supplier purchase in `raw_material_purchases`, increments `qty_on_hand`, and appends `raw_material_movements` (`purchase_in`) |
| `GET` | `/api/v1/seller/erp/raw-materials/{material_id}/movements` | Approved `seller` (Owner) | Audit ledger of raw material receipts and production consumptions |
| `GET` | `/api/v1/seller/erp/bom` | Approved `seller` | Lists `bom_items` (`?variant_id=...`) |
| `POST` | `/api/v1/seller/erp/bom` | Approved `seller` | Defines BOM ingredient (`variant_id`, `raw_material_id`, `qty_per_unit`, `wastage_percent`) |
| `DELETE` | `/api/v1/seller/erp/bom/{bom_item_id}` | Approved `seller` (Owner) | Removes BOM ingredient |
| `GET` | `/api/v1/seller/erp/production-orders` | Approved `seller` | Lists `production_orders` |
| `POST` | `/api/v1/seller/erp/production-orders` | Approved `seller` | Creates `planned` production order (`variant_id`, `planned_qty`, `target_warehouse_id`, schedule dates) |
| `POST` | `/api/v1/seller/erp/production-orders/{po_id}/start` | Approved `seller` (Owner) | Locks `raw_materials` (`FOR UPDATE`), verifies sufficient material per BOM + wastage, deducts `qty_on_hand`, writes `raw_material_movements` (`production_issue`) + `production_material_consumptions`, sets status `in_progress` |
| `POST` | `/api/v1/seller/erp/production-orders/{po_id}/complete` | Approved `seller` (Owner) | Records `produced_good_qty`, `rejected_qty`, optional actual material variance; if `create_inbound_asn=true`, creates draft `inbound_shipments` row to `target_warehouse_id` |

---

### 3.10 Seller AI Copilot (`/api/v1/seller/ai`)
| Method | Path | Roles | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/seller/ai/demand-forecast` | Approved `seller` | Runs `pandas` + `scikit-learn` (`joblib` model or cold-start fallback) for seller's `{ variant_id, warehouse_id?, horizon_days }` (`7|14|30|60|90`), persists & returns `demand_forecasts` |
| `GET` | `/api/v1/seller/ai/demand-forecast` | Approved `seller` | Lists previously generated demand forecasts |
| `POST` | `/api/v1/seller/ai/inventory-prediction` | Approved `seller` | Combines latest demand velocity with live `inventory_balances` to calculate `estimated_days_to_stockout`, `stockout_risk_level`, `recommended_restock_qty`, and `recommended_production_qty`, persisted to `inventory_predictions` |
| `GET` | `/api/v1/seller/ai/inventory-prediction` | Approved `seller` | Lists current stockout & restock recommendations |
| `POST` | `/api/v1/seller/ai/catalog-generate` | Approved `seller` | Accepts `{ "input_keywords": "...", "input_attributes": {...} }`; runs `TfidfVectorizer` + category/price estimator to return suggested `category_id`, `suggested_title`, `suggested_description`, `suggested_hsn_code`, `suggested_attributes`, `suggested_price_min`/`max`, and nearest existing `catalog_products` (preventing duplicates!) |

---

### 3.11 Warehouse Staff Operations (`/api/v1/warehouse`)
*(Requires `warehouse_staff` role AND active assignment in `warehouse_staff_assignments` for `{warehouse_id}`, or `admin` role.)*

| Method | Path | Roles | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/warehouse/my-warehouses` | `warehouse_staff`, `admin` | Lists warehouses assigned to the logged-in staff user |
| `GET` | `/api/v1/warehouse/{warehouse_id}/zones` | Assigned Staff / `admin` | Lists `warehouse_zones` |
| `POST` | `/api/v1/warehouse/{warehouse_id}/zones` | Assigned Staff / `admin` | Creates zone (`receiving`, `storage`, `cold_storage`, `quarantine`, `packing`, `dispatch`) |
| `GET` | `/api/v1/warehouse/{warehouse_id}/bins` | Assigned Staff / `admin` | Lists `warehouse_bins` (`?zone_id=...&is_pickable=...`) |
| `POST` | `/api/v1/warehouse/{warehouse_id}/bins` | Assigned Staff / `admin` | Creates bin (`bin_code`, `zone_id`, `is_pickable`, `max_weight_kg`) |
| `GET` | `/api/v1/warehouse/{warehouse_id}/inbound-shipments` | Assigned Staff / `admin` | Lists incoming seller ASNs (`?status=...`) |
| `POST` | `/api/v1/warehouse/{warehouse_id}/inbound-shipments/{inbound_id}/arrive` | Assigned Staff / `admin` | Marks ASN `arrived` at dock |
| `POST` | `/api/v1/warehouse/{warehouse_id}/inbound-shipments/{inbound_id}/receive` | Assigned Staff / `admin` | Records inspection per item (`received_good_qty`, `received_damaged_qty`, `receiving_bin_id`, `quarantine_bin_id`), creates `inventory_lots`, updates/inserts `inventory_balances`, and appends `inventory_movements` (`inbound_receive`) |
| `POST` | `/api/v1/warehouse/{warehouse_id}/inventory/putaway` | Assigned Staff / `admin` | Moves stock from receiving bin to pickable storage bin (`putaway_out` + `putaway_in` ledger pair) |
| `POST` | `/api/v1/warehouse/{warehouse_id}/inventory/transfer` | Assigned Staff / `admin` | Moves available (unreserved) stock between bins (`bin_transfer_out` + `bin_transfer_in`) |
| `POST` | `/api/v1/warehouse/{warehouse_id}/inventory/adjust` | Assigned Staff / `admin` | Cycle count or damage write-off with mandatory `reason`; rejects any delta that would violate `qty_on_hand >= qty_reserved >= 0` |
| `GET` | `/api/v1/warehouse/{warehouse_id}/inventory` | Assigned Staff / `admin` | Lists `inventory_balances` filterable by `seller_id`, `variant_id`, `bin_id`, `lot_id` |
| `GET` | `/api/v1/warehouse/{warehouse_id}/inventory/movements` | Assigned Staff / `admin` | Audit ledger of all `inventory_movements` in this warehouse |
| `GET` | `/api/v1/warehouse/{warehouse_id}/pick-tasks` | Assigned Staff / `admin` | Lists `pick_tasks` (`queued`, `assigned`, `picking`, `picked`) |
| `POST` | `/api/v1/warehouse/{warehouse_id}/pick-tasks/{pick_task_id}/claim` | Assigned Staff / `admin` | Assigns pick task to current warehouse operator (`picking`) |
| `POST` | `/api/v1/warehouse/{warehouse_id}/pick-tasks/{pick_task_id}/complete-pick` | Assigned Staff / `admin` | Confirms picked `bin_id`/`lot_id` quantities, updates `stock_reservations` to `picked`, creates/updates `shipments` (`pending_pack`) & `shipment_items` |
| `POST` | `/api/v1/warehouse/{warehouse_id}/shipments/{shipment_id}/pack` | Assigned Staff / `admin` | Records `package_weight_grams`, `package_dimensions_cm`, transitions shipment to `packed` |
| `POST` | `/api/v1/warehouse/{warehouse_id}/shipments/{shipment_id}/dispatch` | Assigned Staff / `admin` | Records `carrier_name`, `awb_tracking_number`; atomically deducts `qty_on_hand` & `qty_reserved` (`pick_dispatch` movement), marks shipment `dispatched`, updates `orders.status` (`partially_shipped` or `shipped`), logs `shipment_tracking_events` |
| `POST` | `/api/v1/warehouse/{warehouse_id}/shipments/{shipment_id}/tracking-events` | Assigned Staff / `admin` | Adds transit/delivery event; when `status = 'delivered'`, checks if all order shipments are delivered (`orders.status = 'delivered'`) and posts `sale_credit` + `commission_debit` (`held`) into `seller_ledger_entries` |
| `POST` | `/api/v1/warehouse/{warehouse_id}/returns/{return_id}/receive-inspect` | Assigned Staff / `admin` | Marks return received at warehouse and records `inspection_outcome` (`restockable` -> creates/increments balance via `return_restock`, `damaged_writeoff`, or `return_to_seller`) |

---

### 3.12 Admin Operations (`/api/v1/admin`)
*(Strictly requires `admin` role.)*

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/admin/sellers` | Lists sellers filtered by `?onboarding_status=submitted|under_review|approved|rejected` |
| `GET` | `/api/v1/admin/sellers/{seller_id}` | Full seller KYC view including `seller_documents` metadata |
| `PATCH` | `/api/v1/admin/sellers/{seller_id}/documents/{document_id}` | Marks individual document `verified` or `rejected` with `reviewer_notes` |
| `POST` | `/api/v1/admin/sellers/{seller_id}/decision` | Transitions seller (`under_review`, `approved`, `rejected`, `suspended`). On `approved`, activates `'seller'` in `user_roles` and logs `seller_status_history` |
| `GET` | `/api/v1/admin/catalog/products/pending` | Lists seller-proposed `catalog_products` awaiting moderation |
| `PATCH` | `/api/v1/admin/catalog/products/{product_id}/moderation` | Sets `approved`, `rejected`, or `archived` (with notes) |
| `POST` | `/api/v1/admin/catalog/categories` | Creates new category with default GST and commission rates |
| `PATCH` | `/api/v1/admin/catalog/categories/{category_id}` | Updates category details/rates |
| `GET` | `/api/v1/admin/listings/pending` | Lists pending `seller_listings` |
| `PATCH` | `/api/v1/admin/listings/{listing_id}/approval` | Approves, rejects, or suspends a seller offer |
| `GET` | `/api/v1/admin/commissions` | Lists `commission_rules` |
| `POST` | `/api/v1/admin/commissions` | Creates category or seller+category commission override |
| `PATCH` | `/api/v1/admin/commissions/{rule_id}` | Updates or deactivates commission rule |
| `GET` | `/api/v1/admin/warehouses` | Lists all central warehouses and capacity/staff summaries |
| `POST` | `/api/v1/admin/warehouses` | Creates a new central warehouse |
| `PATCH` | `/api/v1/admin/warehouses/{warehouse_id}` | Updates warehouse active status or contact details |
| `POST` | `/api/v1/admin/warehouses/{warehouse_id}/staff` | Assigns a `user_id` to a warehouse in `warehouse_staff_assignments` (and grants `warehouse_staff` role) |
| `PUT` | `/api/v1/admin/warehouses/{warehouse_id}/serviceability` | Upserts district serviceability (`district_id`, `priority`, `estimated_delivery_days`, `base_shipping_fee`) |
| `GET` | `/api/v1/admin/orders` | Platform-wide order search & status inspection |
| `GET` | `/api/v1/admin/orders/{order_id}` | Full order inspection including reservations, pick tasks, shipments, and payments |
| `GET` | `/api/v1/admin/customers` | Lists registered customer profiles and order summaries |
| `GET` | `/api/v1/admin/returns` | Lists return requests (`?status=requested`) |
| `PATCH` | `/api/v1/admin/returns/{return_id}/decision` | Approves or rejects a customer return request |
| `POST` | `/api/v1/admin/returns/{return_id}/refund` | Processes refund in `refunds`, adjusts `orders.payment_status`, and inserts `return_clawback` + `commission_reversal` in `seller_ledger_entries` |
| `POST` | `/api/v1/admin/settlements/payouts/run` | Promotes matured `held` entries to `eligible` and batches them into `seller_payouts` + `seller_payout_items` |
| `PATCH` | `/api/v1/admin/settlements/payouts/{payout_id}/mark-paid` | Records `bank_utr_number` and `paid_at`, sets payout status `completed`, and marks ledger entries `settled` |
| `GET` | `/api/v1/admin/analytics/overview` | Returns GMV, order counts, district breakdown, warehouse SLA metrics, and top categories for Admin Recharts dashboards |
| `POST` | `/api/v1/admin/ai/retrain` | Retrains `scikit-learn` demand & catalog models from `sales_history_daily` and `catalog_products`, saves `.joblib` artifacts, activates new `ai_model_artifacts` version |
