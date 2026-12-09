"""Phase 3 tests for categories, shared catalog, seller offers, serviceability, and customer cart."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.security import AuthenticatedToken, get_jwt_verifier
from app.main import create_app
from app.models import (
    Base,
    Category,
    District,
    InventoryBalance,
    InventoryLot,
    Pincode,
    Seller,
    State,
    UserProfile,
    UserRole,
    Warehouse,
    WarehouseBin,
    WarehouseServiceability,
    WarehouseZone,
)


class Phase3TokenVerifier:
    def __init__(self, tokens: dict[str, AuthenticatedToken]) -> None:
        self.tokens = tokens

    def verify_token(self, token: str) -> AuthenticatedToken:
        if token not in self.tokens:
            raise AppException(401, "AUTH_TOKEN_INVALID", "Invalid token.")
        return self.tokens[token]


@pytest.fixture
def phase3_env() -> Generator[dict[str, object], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    tables = [t for t in Base.metadata.sorted_tables if t.schema != "auth"]
    Base.metadata.create_all(bind=engine, tables=tables)

    SessionTesting = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)
    db = SessionTesting()

    tn = State(id=uuid.uuid4(), code="TN", name="Tamil Nadu", gst_state_code="33", is_launch_active=True)
    mdu = District(id=uuid.uuid4(), state_id=tn.id, name="Madurai", code="TN-MDU", is_active=True)
    erd = District(id=uuid.uuid4(), state_id=tn.id, name="Erode", code="TN-ERD", is_active=True)
    unserv_dist = District(id=uuid.uuid4(), state_id=tn.id, name="Nilgiris", code="TN-NLG", is_active=True)
    db.add_all([tn, mdu, erd, unserv_dist])
    db.flush()

    pin_mdu = Pincode(id=uuid.uuid4(), code="625001", district_id=mdu.id, locality_name="Madurai Town", is_serviceable=True)
    pin_erd = Pincode(id=uuid.uuid4(), code="638001", district_id=erd.id, locality_name="Erode Market", is_serviceable=True)
    pin_nlg = Pincode(id=uuid.uuid4(), code="643001", district_id=unserv_dist.id, locality_name="Ooty Hills", is_serviceable=False)
    db.add_all([pin_mdu, pin_erd, pin_nlg])
    db.flush()

    wh_mdu = Warehouse(
        id=uuid.uuid4(),
        code="TN-MDU-01",
        name="Madurai Hub",
        address_line1="Kappalur",
        city="Madurai",
        pincode_id=pin_mdu.id,
        is_active=True,
    )
    wh_cbe = Warehouse(
        id=uuid.uuid4(),
        code="TN-CBE-01",
        name="Coimbatore Hub",
        address_line1="Kurichi",
        city="Coimbatore",
        pincode_id=pin_erd.id,
        is_active=True,
    )
    db.add_all([wh_mdu, wh_cbe])
    db.flush()

    zone_mdu = WarehouseZone(warehouse_id=wh_mdu.id, code="STR-01", name="Storage", zone_type="storage")
    zone_cbe = WarehouseZone(warehouse_id=wh_cbe.id, code="STR-01", name="Storage", zone_type="storage")
    db.add_all([zone_mdu, zone_cbe])
    db.flush()

    bin_mdu = WarehouseBin(warehouse_id=wh_mdu.id, zone_id=zone_mdu.id, bin_code="A-01", is_pickable=True, is_active=True)
    bin_cbe = WarehouseBin(warehouse_id=wh_cbe.id, zone_id=zone_cbe.id, bin_code="B-01", is_pickable=True, is_active=True)
    db.add_all([bin_mdu, bin_cbe])

    db.add_all([
        WarehouseServiceability(
            warehouse_id=wh_mdu.id,
            district_id=mdu.id,
            priority=1,
            estimated_delivery_days=1,
            base_shipping_fee="30.00",
            is_active=True,
        ),
        WarehouseServiceability(
            warehouse_id=wh_cbe.id,
            district_id=erd.id,
            priority=1,
            estimated_delivery_days=2,
            base_shipping_fee="35.00",
            is_active=True,
        ),
    ])

    cat_spice = Category(
        id=uuid.uuid4(),
        name="Spices & Condiments",
        slug="spices-condiments",
        default_gst_rate="5.00",
        default_commission_rate="8.00",
        is_active=True,
    )
    cat_inactive = Category(
        id=uuid.uuid4(),
        name="Archived Category",
        slug="archived-cat",
        default_gst_rate="12.00",
        default_commission_rate="10.00",
        is_active=False,
    )
    db.add_all([cat_spice, cat_inactive])

    cust_a_id = uuid.uuid4()
    cust_b_id = uuid.uuid4()
    seller_a_uid = uuid.uuid4()
    seller_b_uid = uuid.uuid4()
    draft_seller_uid = uuid.uuid4()
    admin_uid = uuid.uuid4()

    db.add_all([
        UserProfile(id=cust_a_id, full_name="Customer A", email="ca@example.in", preferred_language="en", is_active=True),
        UserProfile(id=cust_b_id, full_name="Customer B", email="cb@example.in", preferred_language="ta", is_active=True),
        UserProfile(id=seller_a_uid, full_name="Seller A", email="sa@example.in", preferred_language="ta", is_active=True),
        UserProfile(id=seller_b_uid, full_name="Seller B", email="sb@example.in", preferred_language="en", is_active=True),
        UserProfile(id=draft_seller_uid, full_name="Draft Seller", email="ds@example.in", preferred_language="en", is_active=True),
        UserProfile(id=admin_uid, full_name="Admin", email="admin@example.in", preferred_language="en", is_active=True),
    ])
    db.flush()

    db.add_all([
        UserRole(user_id=cust_a_id, role="customer"),
        UserRole(user_id=cust_b_id, role="customer"),
        UserRole(user_id=seller_a_uid, role="customer"),
        UserRole(user_id=seller_a_uid, role="seller"),
        UserRole(user_id=seller_b_uid, role="customer"),
        UserRole(user_id=seller_b_uid, role="seller"),
        UserRole(user_id=draft_seller_uid, role="customer"),
        UserRole(user_id=draft_seller_uid, role="seller"),
        UserRole(user_id=admin_uid, role="admin"),
    ])

    seller_a = Seller(
        id=uuid.uuid4(),
        user_id=seller_a_uid,
        business_name="Cauvery Spice Collective",
        legal_name="Cauvery FPO",
        seller_type="fpo_cooperative",
        pan_number="ABCDE1234F",
        bank_account_holder="Cauvery",
        bank_account_number_last4="1111",
        bank_account_number_encrypted="enc",
        bank_ifsc_code="SBIN0001111",
        origin_address="Erode Main Rd",
        origin_pincode_id=pin_erd.id,
        onboarding_status="approved",
    )
    seller_b = Seller(
        id=uuid.uuid4(),
        user_id=seller_b_uid,
        business_name="Kongu Natural Farms",
        legal_name="Kongu Farms LLP",
        seller_type="shg_collective",
        pan_number="FGHIJ5678K",
        bank_account_holder="Kongu",
        bank_account_number_last4="2222",
        bank_account_number_encrypted="enc",
        bank_ifsc_code="SBIN0002222",
        origin_address="Madurai Bypass",
        origin_pincode_id=pin_mdu.id,
        onboarding_status="approved",
    )
    draft_seller = Seller(
        id=uuid.uuid4(),
        user_id=draft_seller_uid,
        business_name="Unapproved Farm",
        legal_name="Unapproved",
        seller_type="individual_artisan",
        pan_number="KLMNO9012P",
        bank_account_holder="Draft",
        bank_account_number_last4="3333",
        bank_account_number_encrypted="enc",
        bank_ifsc_code="SBIN0003333",
        origin_address="Erode",
        origin_pincode_id=pin_erd.id,
        onboarding_status="submitted",
    )
    db.add_all([seller_a, seller_b, draft_seller])
    db.commit()

    ids = {
        "cat_spice_id": cat_spice.id,
        "erd_id": erd.id,
        "wh_mdu_id": wh_mdu.id,
        "wh_cbe_id": wh_cbe.id,
        "bin_mdu_id": bin_mdu.id,
        "bin_cbe_id": bin_cbe.id,
        "seller_a_id": seller_a.id,
        "seller_b_id": seller_b.id,
    }
    db.close()

    tokens = {
        "cust_a": AuthenticatedToken(user_id=cust_a_id, email="ca@example.in", claims={}),
        "cust_b": AuthenticatedToken(user_id=cust_b_id, email="cb@example.in", claims={}),
        "seller_a": AuthenticatedToken(user_id=seller_a_uid, email="sa@example.in", claims={}),
        "seller_b": AuthenticatedToken(user_id=seller_b_uid, email="sb@example.in", claims={}),
        "draft_seller": AuthenticatedToken(user_id=draft_seller_uid, email="ds@example.in", claims={}),
        "admin": AuthenticatedToken(user_id=admin_uid, email="admin@example.in", claims={}),
    }

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        session = SessionTesting()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_jwt_verifier] = lambda: Phase3TokenVerifier(tokens)

    with TestClient(app) as client:
        yield {
            "client": client,
            "SessionTesting": SessionTesting,
            **ids,
        }


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def test_categories_and_admin_category_management(phase3_env: dict[str, object]) -> None:
    client: TestClient = phase3_env["client"]  # type: ignore[assignment]

    # Public endpoint returns only active categories
    pub_cats = client.get("/api/v1/catalog/categories")
    assert pub_cats.status_code == 200
    assert [c["slug"] for c in pub_cats.json()] == ["spices-condiments"]

    # Customer forbidden from creating category
    assert (
        client.post(
            "/api/v1/admin/catalog/categories",
            headers=_hdr("cust_a"),
            json={"name": "Fake Cat"},
        ).status_code
        == 403
    )

    # Admin creates and updates category
    created = client.post(
        "/api/v1/admin/catalog/categories",
        headers=_hdr("admin"),
        json={
            "name": "Cold-Pressed Oils",
            "default_gst_rate": "5.00",
            "default_commission_rate": "8.00",
        },
    )
    assert created.status_code == 201
    cat_id = created.json()["id"]
    assert created.json()["slug"] == "cold-pressed-oils"

    # Duplicate slug rejected
    dup = client.post(
        "/api/v1/admin/catalog/categories",
        headers=_hdr("admin"),
        json={"name": "Cold Pressed Oils"},
    )
    assert dup.status_code == 409

    patched = client.patch(
        f"/api/v1/admin/catalog/categories/{cat_id}",
        headers=_hdr("admin"),
        json={"is_active": False},
    )
    assert patched.status_code == 200 and patched.json()["is_active"] is False
    assert [c["slug"] for c in client.get("/api/v1/catalog/categories").json()] == ["spices-condiments"]


def test_shared_catalog_multi_seller_offers_serviceability_and_cart_flow(
    phase3_env: dict[str, object],
) -> None:
    client: TestClient = phase3_env["client"]  # type: ignore[assignment]
    SessionTesting = phase3_env["SessionTesting"]
    cat_spice_id = str(phase3_env["cat_spice_id"])
    erd_id = str(phase3_env["erd_id"])

    # Unapproved/draft seller cannot propose or create offers
    unapproved_res = client.post(
        "/api/v1/seller/catalog/proposals",
        headers=_hdr("draft_seller"),
        json={
            "category_id": cat_spice_id,
            "title": "Blocked Proposal",
            "description": "Long enough description here",
            "hsn_code": "09103030",
            "gst_rate": "5.00",
            "variants": [
                {
                    "sku_code": "BLK-001",
                    "variant_label": "500g",
                    "unit_of_measure": "g",
                    "net_quantity": 500,
                    "gross_weight_grams": 520,
                }
            ],
        },
    )
    assert unapproved_res.status_code == 403
    assert unapproved_res.json()["error"]["code"] == "SELLER_NOT_APPROVED"

    # Approved Seller A proposes a canonical turmeric product
    prop = client.post(
        "/api/v1/seller/catalog/proposals",
        headers=_hdr("seller_a"),
        json={
            "category_id": cat_spice_id,
            "title": "Erode GI Certified Organic Turmeric Powder",
            "brand_or_gi_tag": "Erode Turmeric GI",
            "description": "Sun-dried high-curcumin Erode turmeric freshly stone-milled.",
            "hsn_code": "09103030",
            "gst_rate": "5.00",
            "origin_district_id": erd_id,
            "variants": [
                {
                    "sku_code": "GK-TURM-500G",
                    "variant_label": "500g Glass Jar",
                    "unit_of_measure": "g",
                    "net_quantity": 500,
                    "gross_weight_grams": 650,
                }
            ],
        },
    )
    assert prop.status_code == 201
    assert prop.json()["moderation_status"] == "pending"
    product_id = prop.json()["id"]
    variant_id = prop.json()["variants"][0]["id"]
    product_slug = prop.json()["slug"]

    # Pending product must not be visible on public storefront
    assert client.get("/api/v1/catalog/products").json()["total"] == 0

    # Admin moderates & approves canonical product
    pending = client.get("/api/v1/admin/catalog/products/pending", headers=_hdr("admin"))
    assert len(pending.json()) == 1
    mod = client.patch(
        f"/api/v1/admin/catalog/products/{product_id}/moderation",
        headers=_hdr("admin"),
        json={"moderation_status": "approved", "moderation_notes": "Verified GI specs"},
    )
    assert mod.status_code == 200 and mod.json()["moderation_status"] == "approved"

    # Seller B searches shared catalog and finds Seller A's canonical product (avoids duplicates)
    shared = client.get("/api/v1/seller/catalog/search?q=Turmeric", headers=_hdr("seller_b"))
    assert shared.status_code == 200 and len(shared.json()) == 1

    # Both Seller A and Seller B attach offers to the exact same variant
    bad_price = client.post(
        "/api/v1/seller/listings",
        headers=_hdr("seller_a"),
        json={"variant_id": variant_id, "mrp": 200, "selling_price": 250},
    )
    assert bad_price.status_code == 422

    offer_a = client.post(
        "/api/v1/seller/listings",
        headers=_hdr("seller_a"),
        json={"variant_id": variant_id, "mrp": 280, "selling_price": 240, "min_order_qty": 1, "max_order_qty": 10},
    )
    offer_b = client.post(
        "/api/v1/seller/listings",
        headers=_hdr("seller_b"),
        json={"variant_id": variant_id, "mrp": 280, "selling_price": 225, "min_order_qty": 2, "max_order_qty": 20},
    )
    assert offer_a.status_code == 201 and offer_b.status_code == 201
    listing_a_id = offer_a.json()["id"]
    listing_b_id = offer_b.json()["id"]

    # Seller B cannot modify Seller A's listing
    assert (
        client.patch(
            f"/api/v1/seller/listings/{listing_a_id}",
            headers=_hdr("seller_b"),
            json={"selling_price": 199},
        ).status_code
        == 403
    )

    # Admin approves both seller listings
    assert len(client.get("/api/v1/admin/listings/pending", headers=_hdr("admin")).json()) == 2
    assert (
        client.patch(
            f"/api/v1/admin/listings/{listing_a_id}/approval",
            headers=_hdr("admin"),
            json={"approval_status": "approved"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/admin/listings/{listing_b_id}/approval",
            headers=_hdr("admin"),
            json={"approval_status": "approved"},
        ).status_code
        == 200
    )

    # Seed real warehouse stock in SQLite test DB:
    # Seller B has 12 units in Madurai (serviceable by 625001)
    # Seller A has 7 units in Coimbatore (serviceable by 638001, NOT 625001)
    with SessionTesting() as db:  # type: ignore[operator]
        v_uuid = uuid.UUID(variant_id)
        lot_b = InventoryLot(
            lot_number="LOT-MDU-B-01",
            seller_id=phase3_env["seller_b_id"],
            variant_id=v_uuid,
            warehouse_id=phase3_env["wh_mdu_id"],
            qc_status="passed",
            expiry_date=date.today() + timedelta(days=180),
        )
        lot_a = InventoryLot(
            lot_number="LOT-CBE-A-01",
            seller_id=phase3_env["seller_a_id"],
            variant_id=v_uuid,
            warehouse_id=phase3_env["wh_cbe_id"],
            qc_status="passed",
            expiry_date=date.today() + timedelta(days=180),
        )
        db.add_all([lot_b, lot_a])
        db.flush()
        db.add_all([
            InventoryBalance(
                seller_id=phase3_env["seller_b_id"],
                variant_id=v_uuid,
                warehouse_id=phase3_env["wh_mdu_id"],
                bin_id=phase3_env["bin_mdu_id"],
                lot_id=lot_b.id,
                qty_on_hand=15,
                qty_reserved=3,
            ),
            InventoryBalance(
                seller_id=phase3_env["seller_a_id"],
                variant_id=v_uuid,
                warehouse_id=phase3_env["wh_cbe_id"],
                bin_id=phase3_env["bin_cbe_id"],
                lot_id=lot_a.id,
                qty_on_hand=7,
                qty_reserved=0,
            ),
        ])
        db.commit()

    # Storefront returns 1 canonical product aggregating lowest offer (225) and total stock (19)
    storefront = client.get("/api/v1/catalog/products?q=Turmeric")
    assert storefront.status_code == 200
    assert storefront.json()["total"] == 1
    card = storefront.json()["items"][0]
    assert card["offer_count"] == 2
    assert card["lowest_price"] == "225.00"
    assert card["total_available_qty"] == 19

    # Filtering by pincode 625001 scopes stock strictly to Madurai hub (12) and attaches ETA=1
    mdu_store = client.get("/api/v1/catalog/products?pincode=625001&in_stock_only=true")
    assert mdu_store.status_code == 200
    assert mdu_store.json()["items"][0]["total_available_qty"] == 12
    assert mdu_store.json()["items"][0]["estimated_delivery_days"] == 1

    # Unserviceable pincode 643001 excludes from in_stock_only
    nlg_store = client.get("/api/v1/catalog/products?pincode=643001&in_stock_only=true")
    assert nlg_store.status_code == 200 and nlg_store.json()["total"] == 0

    # Invalid pincode format returns 422
    assert client.get("/api/v1/catalog/products?pincode=012345").status_code == 422

    # Product detail offer comparison lists both sellers sorted by selling_price ASC
    detail = client.get(f"/api/v1/catalog/products/{product_slug}?pincode=625001")
    assert detail.status_code == 200
    offers = detail.json()["variants"][0]["offers"]
    assert [o["seller_name"] for o in offers] == ["Kongu Natural Farms", "Cauvery Spice Collective"]
    assert [o["selling_price"] for o in offers] == ["225.00", "240.00"]
    assert [o["available_qty"] for o in offers] == [12, 0]

    # Customer Cart operations: enforces min_order_qty, server pricing, GST, serviceability, & ownership
    # Offer B has min_order_qty=2 -> qty=1 rejected
    assert (
        client.post(
            "/api/v1/cart/items",
            headers=_hdr("cust_a"),
            json={"listing_id": listing_b_id, "quantity": 1},
        ).status_code
        == 422
    )

    added = client.post(
        "/api/v1/cart/items?pincode=625001",
        headers=_hdr("cust_a"),
        json={"listing_id": listing_b_id, "quantity": 2},
    )
    assert added.status_code == 201
    cart_data = added.json()
    assert cart_data["total_quantity"] == 2
    assert cart_data["subtotal_amount"] == "450.00"
    assert cart_data["estimated_tax_amount"] == "22.50"  # 5% of 450
    assert cart_data["serviceability"]["estimated_shipping_fee"] == "30.00"
    assert cart_data["estimated_total_amount"] == "502.50"
    cart_item_id = cart_data["items"][0]["id"]

    # Customer B cannot see, update, or delete Customer A's cart item
    assert client.get("/api/v1/cart", headers=_hdr("cust_b")).json()["items"] == []
    assert (
        client.patch(
            f"/api/v1/cart/items/{cart_item_id}",
            headers=_hdr("cust_b"),
            json={"quantity": 3},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/cart/items/{cart_item_id}", headers=_hdr("cust_b")).status_code == 404

    # Customer A updates quantity and removes via quantity=0
    upd = client.patch(
        f"/api/v1/cart/items/{cart_item_id}?pincode=625001",
        headers=_hdr("cust_a"),
        json={"quantity": 4},
    )
    assert upd.status_code == 200 and upd.json()["subtotal_amount"] == "900.00"

    removed = client.patch(
        f"/api/v1/cart/items/{cart_item_id}",
        headers=_hdr("cust_a"),
        json={"quantity": 0},
    )
    assert removed.status_code == 200 and removed.json()["items"] == []
