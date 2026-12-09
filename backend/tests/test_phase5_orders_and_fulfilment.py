"""Phase 5 tests for atomic checkout, simulated payments, warehouse fulfilment, isolation, and inventory consistency."""

from __future__ import annotations

import os
import uuid
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.security import AuthenticatedToken, get_jwt_verifier
from app.main import create_app
from app.models import (
    Base,
    CatalogProduct,
    Category,
    District,
    InventoryBalance,
    InventoryLot,
    InventoryMovement,
    Order,
    Pincode,
    ProductVariant,
    Seller,
    SellerListing,
    State,
    StockReservation,
    UserAddress,
    UserProfile,
    UserRole,
    Warehouse,
    WarehouseBin,
    WarehouseServiceability,
    WarehouseStaffAssignment,
    WarehouseZone,
)


class Phase5TokenVerifier:
    def __init__(self, tokens: dict[str, AuthenticatedToken]) -> None:
        self.tokens = tokens

    def verify_token(self, token: str) -> AuthenticatedToken:
        if token not in self.tokens:
            raise AppException(401, "AUTH_TOKEN_INVALID", "Invalid token.")
        return self.tokens[token]


@pytest.fixture
def phase5_env() -> Generator[dict[str, object], None, None]:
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
    cbe = District(id=uuid.uuid4(), state_id=tn.id, name="Coimbatore", code="TN-CBE", is_active=True)
    nlg = District(id=uuid.uuid4(), state_id=tn.id, name="Nilgiris", code="TN-NLG", is_active=True)
    db.add_all([tn, mdu, cbe, nlg])
    db.flush()

    pin_mdu = Pincode(id=uuid.uuid4(), code="625001", district_id=mdu.id, locality_name="Madurai Town", is_serviceable=True)
    pin_nlg = Pincode(id=uuid.uuid4(), code="643001", district_id=nlg.id, locality_name="Ooty Hills", is_serviceable=False)
    db.add_all([pin_mdu, pin_nlg])
    db.flush()

    wh_mdu = Warehouse(
        id=uuid.uuid4(),
        code="TN-MDU-01",
        name="Madurai Hub",
        address_line1="Plot 10",
        city="Madurai",
        pincode_id=pin_mdu.id,
        is_active=True,
    )
    wh_cbe = Warehouse(
        id=uuid.uuid4(),
        code="TN-CBE-01",
        name="Coimbatore Hub",
        address_line1="Plot 20",
        city="Coimbatore",
        pincode_id=pin_mdu.id,
        is_active=True,
    )
    db.add_all([wh_mdu, wh_cbe])
    db.flush()

    zone_mdu_str = WarehouseZone(warehouse_id=wh_mdu.id, code="STR-01", name="Storage", zone_type="storage", is_active=True)
    zone_mdu_rcv = WarehouseZone(warehouse_id=wh_mdu.id, code="RCV-01", name="Receiving", zone_type="receiving", is_active=True)
    zone_cbe_str = WarehouseZone(warehouse_id=wh_cbe.id, code="STR-01", name="Storage", zone_type="storage", is_active=True)
    db.add_all([zone_mdu_str, zone_mdu_rcv, zone_cbe_str])
    db.flush()

    bin_mdu_pick = WarehouseBin(warehouse_id=wh_mdu.id, zone_id=zone_mdu_str.id, bin_code="STR-A01", is_pickable=True, is_active=True)
    bin_mdu_nopick = WarehouseBin(warehouse_id=wh_mdu.id, zone_id=zone_mdu_rcv.id, bin_code="RCV-D01", is_pickable=False, is_active=True)
    bin_cbe_pick = WarehouseBin(warehouse_id=wh_cbe.id, zone_id=zone_cbe_str.id, bin_code="CBE-A01", is_pickable=True, is_active=True)
    db.add_all([bin_mdu_pick, bin_mdu_nopick, bin_cbe_pick])

    db.add(
        WarehouseServiceability(
            warehouse_id=wh_mdu.id,
            district_id=mdu.id,
            priority=1,
            estimated_delivery_days=1,
            base_shipping_fee="30.00",
            is_active=True,
        )
    )

    cat = Category(
        id=uuid.uuid4(),
        name="Spices & Oils",
        slug="spices-oils",
        default_gst_rate="5.00",
        default_commission_rate="8.00",
        is_active=True,
    )
    db.add(cat)
    db.flush()

    cust_a_uid = uuid.uuid4()
    cust_b_uid = uuid.uuid4()
    seller_uid = uuid.uuid4()
    staff_mdu_uid = uuid.uuid4()
    staff_cbe_uid = uuid.uuid4()
    admin_uid = uuid.uuid4()

    db.add_all([
        UserProfile(id=cust_a_uid, full_name="Arun Customer", email="arun@example.in", is_active=True),
        UserProfile(id=cust_b_uid, full_name="Bala Customer", email="bala@example.in", is_active=True),
        UserProfile(id=seller_uid, full_name="Seller User", email="seller@example.in", is_active=True),
        UserProfile(id=staff_mdu_uid, full_name="MDU Picker", email="mdu@example.in", is_active=True),
        UserProfile(id=staff_cbe_uid, full_name="CBE Ops", email="cbe@example.in", is_active=True),
        UserProfile(id=admin_uid, full_name="Admin Ops", email="admin@example.in", is_active=True),
    ])
    db.flush()

    db.add_all([
        UserRole(user_id=cust_a_uid, role="customer", is_active=True),
        UserRole(user_id=cust_b_uid, role="customer", is_active=True),
        UserRole(user_id=seller_uid, role="customer", is_active=True),
        UserRole(user_id=seller_uid, role="seller", is_active=True),
        UserRole(user_id=staff_mdu_uid, role="warehouse_staff", is_active=True),
        UserRole(user_id=staff_cbe_uid, role="warehouse_staff", is_active=True),
        UserRole(user_id=admin_uid, role="admin", is_active=True),
    ])

    db.add_all([
        WarehouseStaffAssignment(user_id=staff_mdu_uid, warehouse_id=wh_mdu.id, is_active=True),
        WarehouseStaffAssignment(user_id=staff_cbe_uid, warehouse_id=wh_cbe.id, is_active=True),
    ])

    addr_a = UserAddress(
        id=uuid.uuid4(),
        user_id=cust_a_uid,
        label="Home",
        recipient_name="Arun Kumar",
        recipient_phone="+919876543210",
        address_line1="12 Temple St",
        city_or_village="Madurai",
        pincode_id=pin_mdu.id,
        is_default=True,
    )
    addr_a_unserv = UserAddress(
        id=uuid.uuid4(),
        user_id=cust_a_uid,
        label="Hills",
        recipient_name="Arun Kumar",
        recipient_phone="+919876543210",
        address_line1="5 Hill View",
        city_or_village="Ooty",
        pincode_id=pin_nlg.id,
        is_default=False,
    )
    addr_b = UserAddress(
        id=uuid.uuid4(),
        user_id=cust_b_uid,
        label="Home",
        recipient_name="Bala",
        recipient_phone="+919111111111",
        address_line1="88 South Gate",
        city_or_village="Madurai",
        pincode_id=pin_mdu.id,
        is_default=True,
    )
    db.add_all([addr_a, addr_a_unserv, addr_b])

    seller = Seller(
        id=uuid.uuid4(),
        user_id=seller_uid,
        business_name="Cauvery Harvest FPO",
        legal_name="Cauvery Harvest",
        seller_type="fpo_cooperative",
        pan_number="ABCDE1234F",
        bank_account_holder="Cauvery",
        bank_account_number_last4="1111",
        bank_account_number_encrypted="enc",
        bank_ifsc_code="SBIN0001111",
        origin_address="Erode Rd",
        origin_pincode_id=pin_mdu.id,
        onboarding_status="approved",
    )
    db.add(seller)
    db.flush()

    prod_spice = CatalogProduct(
        id=uuid.uuid4(),
        category_id=cat.id,
        title="Erode Turmeric Powder",
        slug="erode-turmeric-powder",
        description="GI tagged turmeric.",
        hsn_code="09103030",
        gst_rate="5.00",
        origin_district_id=mdu.id,
        attributes={},
        moderation_status="approved",
        is_active=True,
    )
    prod_oil = CatalogProduct(
        id=uuid.uuid4(),
        category_id=cat.id,
        title="Chekku Sesame Oil",
        slug="chekku-sesame-oil",
        description="Cold-pressed gingelly oil.",
        hsn_code="15155091",
        gst_rate="5.00",
        origin_district_id=mdu.id,
        attributes={},
        moderation_status="approved",
        is_active=True,
    )
    db.add_all([prod_spice, prod_oil])
    db.flush()

    var_spice = ProductVariant(
        id=uuid.uuid4(),
        catalog_product_id=prod_spice.id,
        sku_code="TURM-500",
        variant_label="500g",
        unit_of_measure="g",
        net_quantity=500,
        gross_weight_grams=550,
        is_active=True,
    )
    var_oil = ProductVariant(
        id=uuid.uuid4(),
        catalog_product_id=prod_oil.id,
        sku_code="OIL-1L",
        variant_label="1L Bottle",
        unit_of_measure="l",
        net_quantity=1,
        gross_weight_grams=1100,
        is_active=True,
    )
    db.add_all([var_spice, var_oil])
    db.flush()

    listing_spice = SellerListing(
        id=uuid.uuid4(),
        seller_id=seller.id,
        variant_id=var_spice.id,
        mrp="250.00",
        selling_price="200.00",
        min_order_qty=1,
        max_order_qty=20,
        approval_status="approved",
        is_active=True,
    )
    listing_oil = SellerListing(
        id=uuid.uuid4(),
        seller_id=seller.id,
        variant_id=var_oil.id,
        mrp="400.00",
        selling_price="360.00",
        min_order_qty=1,
        max_order_qty=10,
        approval_status="approved",
        is_active=True,
    )
    db.add_all([listing_spice, listing_oil])
    db.flush()

    # Good pickable spice stock = 5
    lot_spice_good = InventoryLot(
        lot_number="LOT-SPICE-OK",
        seller_id=seller.id,
        variant_id=var_spice.id,
        warehouse_id=wh_mdu.id,
        expiry_date=date.today() + timedelta(days=120),
        qc_status="passed",
    )
    # Damaged & Expired & Non-pickable stock MUST be excluded from checkout
    lot_spice_dmg = InventoryLot(
        lot_number="LOT-SPICE-DMG",
        seller_id=seller.id,
        variant_id=var_spice.id,
        warehouse_id=wh_mdu.id,
        expiry_date=date.today() + timedelta(days=120),
        qc_status="damaged",
    )
    lot_spice_exp = InventoryLot(
        lot_number="LOT-SPICE-EXP",
        seller_id=seller.id,
        variant_id=var_spice.id,
        warehouse_id=wh_mdu.id,
        expiry_date=date.today() - timedelta(days=1),
        qc_status="passed",
    )
    lot_oil_good = InventoryLot(
        lot_number="LOT-OIL-OK",
        seller_id=seller.id,
        variant_id=var_oil.id,
        warehouse_id=wh_mdu.id,
        expiry_date=date.today() + timedelta(days=90),
        qc_status="passed",
    )
    db.add_all([lot_spice_good, lot_spice_dmg, lot_spice_exp, lot_oil_good])
    db.flush()

    bal_spice_good = InventoryBalance(
        seller_id=seller.id,
        variant_id=var_spice.id,
        warehouse_id=wh_mdu.id,
        bin_id=bin_mdu_pick.id,
        lot_id=lot_spice_good.id,
        qty_on_hand=5,
        qty_reserved=0,
    )
    bal_spice_dmg = InventoryBalance(
        seller_id=seller.id,
        variant_id=var_spice.id,
        warehouse_id=wh_mdu.id,
        bin_id=bin_mdu_pick.id,
        lot_id=lot_spice_dmg.id,
        qty_on_hand=10,
        qty_reserved=0,
    )
    bal_spice_exp = InventoryBalance(
        seller_id=seller.id,
        variant_id=var_spice.id,
        warehouse_id=wh_mdu.id,
        bin_id=bin_mdu_pick.id,
        lot_id=lot_spice_exp.id,
        qty_on_hand=10,
        qty_reserved=0,
    )
    bal_spice_nopick = InventoryBalance(
        seller_id=seller.id,
        variant_id=var_spice.id,
        warehouse_id=wh_mdu.id,
        bin_id=bin_mdu_nopick.id,
        lot_id=lot_spice_good.id,
        qty_on_hand=10,
        qty_reserved=0,
    )
    bal_oil_good = InventoryBalance(
        seller_id=seller.id,
        variant_id=var_oil.id,
        warehouse_id=wh_mdu.id,
        bin_id=bin_mdu_pick.id,
        lot_id=lot_oil_good.id,
        qty_on_hand=2,
        qty_reserved=0,
    )
    db.add_all([bal_spice_good, bal_spice_dmg, bal_spice_exp, bal_spice_nopick, bal_oil_good])
    db.commit()

    ids = {
        "wh_mdu_id": str(wh_mdu.id),
        "wh_cbe_id": str(wh_cbe.id),
        "addr_a_id": str(addr_a.id),
        "addr_a_unserv_id": str(addr_a_unserv.id),
        "addr_b_id": str(addr_b.id),
        "listing_spice_id": str(listing_spice.id),
        "listing_oil_id": str(listing_oil.id),
        "bal_spice_good_id": str(bal_spice_good.id),
        "bal_oil_good_id": str(bal_oil_good.id),
    }
    db.close()

    tokens = {
        "cust_a": AuthenticatedToken(user_id=cust_a_uid, email="arun@example.in", claims={}),
        "cust_b": AuthenticatedToken(user_id=cust_b_uid, email="bala@example.in", claims={}),
        "seller": AuthenticatedToken(user_id=seller_uid, email="seller@example.in", claims={}),
        "staff_mdu": AuthenticatedToken(user_id=staff_mdu_uid, email="mdu@example.in", claims={}),
        "staff_cbe": AuthenticatedToken(user_id=staff_cbe_uid, email="cbe@example.in", claims={}),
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
    app.dependency_overrides[get_jwt_verifier] = lambda: Phase5TokenVerifier(tokens)

    with TestClient(app) as client:
        yield {
            "client": client,
            "SessionTesting": SessionTesting,
            **ids,
        }


def _hdr(tok: str, extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {tok}"}
    if extra:
        headers.update(extra)
    return headers


def test_checkout_validation_rollback_price_refresh_and_exclusions(
    phase5_env: dict[str, object],
) -> None:
    client: TestClient = phase5_env["client"]  # type: ignore[assignment]
    SessionTesting = phase5_env["SessionTesting"]
    addr_a_id = str(phase5_env["addr_a_id"])
    addr_a_unserv_id = str(phase5_env["addr_a_unserv_id"])
    addr_b_id = str(phase5_env["addr_b_id"])
    listing_spice_id = str(phase5_env["listing_spice_id"])
    listing_oil_id = str(phase5_env["listing_oil_id"])

    # 1. Empty cart rejection + COD disabled check + missing Idempotency-Key check
    no_key = client.post("/api/v1/orders/checkout", headers=_hdr("cust_a"), json={"address_id": addr_a_id})
    assert no_key.status_code == 422 and no_key.json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"

    cod_res = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-cod-123456"}),
        json={"address_id": addr_a_id, "payment_provider": "cod"},
    )
    assert cod_res.status_code == 422 and cod_res.json()["error"]["code"] == "COD_DISABLED"

    empty_res = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-empty-1234"}),
        json={"address_id": addr_a_id},
    )
    assert empty_res.status_code == 422 and empty_res.json()["error"]["code"] == "EMPTY_CART"

    # 2. Cross-customer address rejection & unserviceable pincode rejection
    client.post("/api/v1/cart/items", headers=_hdr("cust_a"), json={"listing_id": listing_spice_id, "quantity": 2})
    other_addr = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-other-addr"}),
        json={"address_id": addr_b_id},
    )
    assert other_addr.status_code == 404

    unserv = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-unserv-1234"}),
        json={"address_id": addr_a_unserv_id},
    )
    assert unserv.status_code == 422 and unserv.json()["error"]["code"] == "PINCODE_NOT_SERVICEABLE"

    # 3. Reservation rollback on partial failure + exclusion of damaged/expired/non-pickable stock:
    # Cart has Spice=2 (available pickable passed=5, though 30 more units exist in damaged/expired/non-pickable!)
    # Plus Oil=3 (available pickable passed=2 -> insufficient!)
    # Entire checkout MUST fail and spice balance MUST stay at qty_reserved=0, cart MUST stay intact!
    client.post("/api/v1/cart/items", headers=_hdr("cust_a"), json={"listing_id": listing_oil_id, "quantity": 3})
    short_multi = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-short-multi1"}),
        json={"address_id": addr_a_id},
    )
    assert short_multi.status_code == 409 and short_multi.json()["error"]["code"] == "INSUFFICIENT_STOCK"

    with SessionTesting() as db:  # type: ignore[operator]
        bal_spice = db.get(InventoryBalance, uuid.UUID(str(phase5_env["bal_spice_good_id"])))
        assert bal_spice is not None and bal_spice.qty_reserved == 0
        assert db.scalars(select(Order)).all() == []
        assert db.scalars(select(StockReservation)).all() == []

    # Even ordering 6 spice (5 good + 1 from damaged/expired/non-pickable) MUST fail with INSUFFICIENT_STOCK
    client.delete("/api/v1/cart", headers=_hdr("cust_a"))
    client.post("/api/v1/cart/items", headers=_hdr("cust_a"), json={"listing_id": listing_spice_id, "quantity": 6})
    excl_res = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-excl-12345"}),
        json={"address_id": addr_a_id},
    )
    assert excl_res.status_code == 409 and excl_res.json()["error"]["code"] == "INSUFFICIENT_STOCK"

    # 4. Price change between cart add and checkout recalculates on backend
    client.delete("/api/v1/cart", headers=_hdr("cust_a"))
    cart_add = client.post(
        "/api/v1/cart/items",
        headers=_hdr("cust_a"),
        json={"listing_id": listing_spice_id, "quantity": 2},
    )
    assert cart_add.status_code == 201 and cart_add.json()["subtotal_amount"] == "400.00"

    # Seller raises price 200 -> 240 cleanly via Seller API before checkout
    price_upd = client.patch(
        f"/api/v1/seller/listings/{listing_spice_id}",
        headers=_hdr("seller"),
        json={"selling_price": "240.00"},
    )
    assert price_upd.status_code == 200

    chk_ok = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-price-chk-1"}),
        json={"address_id": addr_a_id},
    )
    assert chk_ok.status_code == 201
    chk_json = chk_ok.json()
    assert chk_json["subtotal_amount"] == "480.00"  # 2 * 240.00 live price!
    assert chk_json["tax_amount"] == "24.00"  # 5% of 480
    assert chk_json["shipping_amount"] == "30.00"
    assert chk_json["total_amount"] == "534.00"

    # Idempotent replay returns exact same order without double reservation or failing on empty cart
    replay = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-price-chk-1"}),
        json={"address_id": addr_a_id},
    )
    assert replay.status_code == 201 and replay.json()["order_id"] == chk_json["order_id"]

    # Cart was cleared after successful checkout
    assert client.get("/api/v1/cart", headers=_hdr("cust_a")).json()["items"] == []

    # Stock reserved = 2 (available down from 5 to 3)
    with SessionTesting() as db:  # type: ignore[operator]
        bal_spice = db.get(InventoryBalance, uuid.UUID(str(phase5_env["bal_spice_good_id"])))
        assert bal_spice is not None and bal_spice.qty_on_hand == 5 and bal_spice.qty_reserved == 2


def test_payment_lifecycle_isolation_and_full_warehouse_dispatch(
    phase5_env: dict[str, object],
) -> None:
    client: TestClient = phase5_env["client"]  # type: ignore[assignment]
    SessionTesting = phase5_env["SessionTesting"]
    wh_mdu_id = str(phase5_env["wh_mdu_id"])
    wh_cbe_id = str(phase5_env["wh_cbe_id"])
    addr_a_id = str(phase5_env["addr_a_id"])
    addr_b_id = str(phase5_env["addr_b_id"])
    listing_spice_id = str(phase5_env["listing_spice_id"])
    listing_oil_id = str(phase5_env["listing_oil_id"])

    # Scenario A: Payment failure releases reservation cleanly back to pool
    client.post("/api/v1/cart/items", headers=_hdr("cust_a"), json={"listing_id": listing_oil_id, "quantity": 2})
    ord_fail = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-fail-flow-1"}),
        json={"address_id": addr_a_id},
    )
    assert ord_fail.status_code == 201
    fail_order_id = ord_fail.json()["order_id"]

    # Customer B cannot confirm or read Customer A's order/payment
    assert client.get(f"/api/v1/orders/{fail_order_id}", headers=_hdr("cust_b")).status_code == 403
    assert (
        client.post(
            f"/api/v1/payments/{fail_order_id}/confirm",
            headers=_hdr("cust_b"),
            json={"outcome": "succeeded"},
        ).status_code
        == 403
    )

    # Second buyer fails to reserve oil while Cust A holds last 2 units in active reservation
    client.post("/api/v1/cart/items", headers=_hdr("cust_b"), json={"listing_id": listing_oil_id, "quantity": 1})
    contested = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_b", {"Idempotency-Key": "key-custb-wait1"}),
        json={"address_id": addr_b_id},
    )
    assert contested.status_code == 409 and contested.json()["error"]["code"] == "INSUFFICIENT_STOCK"

    # Simulate payment failure for Cust A -> releases all 2 units of Oil
    failed_pay = client.post(
        f"/api/v1/payments/{fail_order_id}/confirm",
        headers=_hdr("cust_a"),
        json={"outcome": "failed", "failure_reason": "UPI PIN cancelled"},
    )
    assert failed_pay.status_code == 200
    assert failed_pay.json()["status"] == "payment_failed"
    assert failed_pay.json()["payment_status"] == "failed"

    # Re-confirming failed payment is rejected
    assert (
        client.post(
            f"/api/v1/payments/{fail_order_id}/confirm",
            headers=_hdr("cust_a"),
            json={"outcome": "succeeded"},
        ).status_code
        == 409
    )

    # Now Customer B can successfully checkout that exact oil!
    ord_b = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_b", {"Idempotency-Key": "key-custb-retry2"}),
        json={"address_id": addr_b_id},
    )
    assert ord_b.status_code == 201
    ord_b_id = ord_b.json()["order_id"]

    # Check expired reservation sweeping when Cust B cancels/expires vs pays
    # First cancel Cust B's unpaid order cleanly and verify qty_reserved=0
    cancel_b = client.post(f"/api/v1/orders/{ord_b_id}/cancel", headers=_hdr("cust_b"))
    assert cancel_b.status_code == 200 and cancel_b.json()["status"] == "cancelled"
    with SessionTesting() as db:  # type: ignore[operator]
        bal_oil = db.get(InventoryBalance, uuid.UUID(str(phase5_env["bal_oil_good_id"])))
        assert bal_oil is not None and bal_oil.qty_on_hand == 2 and bal_oil.qty_reserved == 0

    # Scenario B: Complete Order -> Payment -> Warehouse Pick -> Pack -> Dispatch -> Inventory Check
    client.post("/api/v1/cart/items", headers=_hdr("cust_a"), json={"listing_id": listing_spice_id, "quantity": 3})
    chk = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-e2e-fulfil-1"}),
        json={"address_id": addr_a_id},
    )
    assert chk.status_code == 201
    order_id = chk.json()["order_id"]

    pay_ok = client.post(
        f"/api/v1/payments/{order_id}/confirm",
        headers=_hdr("cust_a"),
        json={"outcome": "succeeded", "payment_method": "upi"},
    )
    assert pay_ok.status_code == 200
    assert pay_ok.json()["status"] == "confirmed" and pay_ok.json()["payment_status"] == "paid"

    # Duplicate payment confirmation rejected
    dup_pay = client.post(
        f"/api/v1/payments/{order_id}/confirm",
        headers=_hdr("cust_a"),
        json={"outcome": "succeeded"},
    )
    assert dup_pay.status_code == 409 and dup_pay.json()["error"]["code"] == "DUPLICATE_PAYMENT_CONFIRMATION"

    # Warehouse isolation: Coimbatore staff CANNOT view Madurai orders/pick-tasks
    assert client.get(f"/api/v1/warehouse/{wh_mdu_id}/orders", headers=_hdr("staff_cbe")).status_code == 403
    assert client.get(f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks", headers=_hdr("cust_a")).status_code == 403

    # Madurai staff views assigned orders & pick task
    wh_orders = client.get(f"/api/v1/warehouse/{wh_mdu_id}/orders", headers=_hdr("staff_mdu"))
    assert wh_orders.status_code == 200 and len(wh_orders.json()) == 1
    assert wh_orders.json()[0]["order_id"] == order_id

    tasks = client.get(f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks", headers=_hdr("staff_mdu"))
    assert tasks.status_code == 200 and len(tasks.json()) == 1
    pick_task_id = tasks.json()[0]["id"]

    # Wrong warehouse (Admin calling CBE path on MDU pick task) rejected cleanly
    assert (
        client.post(f"/api/v1/warehouse/{wh_cbe_id}/pick-tasks/{pick_task_id}/claim", headers=_hdr("admin")).status_code
        == 403
    )

    # Cannot complete pick before claiming
    assert (
        client.post(
            f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks/{pick_task_id}/complete-pick",
            headers=_hdr("staff_mdu"),
        ).status_code
        == 409
    )

    # Claim pick task -> Complete pick -> stages pending_pack shipment
    claimed = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks/{pick_task_id}/claim",
        headers=_hdr("staff_mdu"),
    )
    assert claimed.status_code == 200 and claimed.json()["status"] == "picking"

    picked_shp = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks/{pick_task_id}/complete-pick",
        headers=_hdr("staff_mdu"),
    )
    assert picked_shp.status_code == 200 and picked_shp.json()["status"] == "pending_pack"
    shipment_id = picked_shp.json()["id"]

    # Duplicate complete-pick rejected
    assert (
        client.post(
            f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks/{pick_task_id}/complete-pick",
            headers=_hdr("staff_mdu"),
        ).status_code
        == 409
    )

    # Cannot dispatch before packing
    pre_disp = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/shipments/{shipment_id}/dispatch",
        headers=_hdr("staff_mdu"),
        json={"carrier_name": "ST Courier", "awb_tracking_number": "AWB999"},
    )
    assert pre_disp.status_code == 409 and pre_disp.json()["error"]["code"] == "INVALID_SHIPMENT_STATE"

    # Pack shipment -> Dispatch shipment
    packed = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/shipments/{shipment_id}/pack",
        headers=_hdr("staff_mdu"),
        json={"package_weight_grams": 1650, "package_dimensions_cm": "24x18x12"},
    )
    assert packed.status_code == 200 and packed.json()["status"] == "packed"

    dispatched = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/shipments/{shipment_id}/dispatch",
        headers=_hdr("staff_mdu"),
        json={"carrier_name": "ST Courier", "awb_tracking_number": "AWB123456"},
    )
    assert dispatched.status_code == 200
    assert dispatched.json()["status"] == "dispatched"
    assert dispatched.json()["order_status"] == "shipped"

    # Cannot cancel order after dispatch
    post_cancel = client.post(f"/api/v1/orders/{order_id}/cancel", headers=_hdr("cust_a"))
    assert post_cancel.status_code == 409 and post_cancel.json()["error"]["code"] == "CANCELLATION_NOT_ALLOWED"

    # Verify inventory balance & audit movements: 5 initial - 3 dispatched = 2 on_hand, 0 reserved!
    with SessionTesting() as db:  # type: ignore[operator]
        bal_spice = db.get(InventoryBalance, uuid.UUID(str(phase5_env["bal_spice_good_id"])))
        assert bal_spice is not None
        assert bal_spice.qty_on_hand == 2
        assert bal_spice.qty_reserved == 0

        disp_movs = db.scalars(
            select(InventoryMovement).where(
                InventoryMovement.reference_type == "shipment",
                InventoryMovement.reference_id == uuid.UUID(shipment_id),
            )
        ).all()
        assert len(disp_movs) == 1
        assert disp_movs[0].movement_type == "pick_dispatch"
        assert disp_movs[0].qty_on_hand_delta == -3
        assert disp_movs[0].qty_reserved_delta == -3
        assert disp_movs[0].balance_on_hand_after == 2
        assert disp_movs[0].balance_reserved_after == 0

    # Customer sees shipped status, AWB tracking, and timeline events
    cust_detail = client.get(f"/api/v1/orders/{order_id}", headers=_hdr("cust_a"))
    assert cust_detail.status_code == 200
    assert cust_detail.json()["status"] == "shipped"
    assert cust_detail.json()["shipments"][0]["awb_tracking_number"] == "AWB123456"
    assert len(cust_detail.json()["shipments"][0]["tracking_events"]) == 3

    # Cross-customer isolation on order list & tracking endpoint
    assert client.get("/api/v1/orders", headers=_hdr("cust_b")).json()["total"] == 1  # only Cust B's cancelled order
    assert (
        client.get(
            f"/api/v1/orders/{order_id}/shipments/{shipment_id}/tracking",
            headers=_hdr("cust_b"),
        ).status_code
        == 403
    )


def test_expired_reservation_rejected_on_payment_confirm(phase5_env: dict[str, object]) -> None:
    client: TestClient = phase5_env["client"]  # type: ignore[assignment]
    SessionTesting = phase5_env["SessionTesting"]
    addr_a_id = str(phase5_env["addr_a_id"])
    listing_oil_id = str(phase5_env["listing_oil_id"])

    client.post("/api/v1/cart/items", headers=_hdr("cust_a"), json={"listing_id": listing_oil_id, "quantity": 1})
    chk = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-exp-test-01"}),
        json={"address_id": addr_a_id},
    )
    assert chk.status_code == 201
    order_id = chk.json()["order_id"]

    # Force reservation expires_at into the past
    with SessionTesting() as db:  # type: ignore[operator]
        res_row = db.scalar(
            select(StockReservation).where(StockReservation.order_id == uuid.UUID(order_id))
        )
        assert res_row is not None
        res_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    exp_pay = client.post(
        f"/api/v1/payments/{order_id}/confirm",
        headers=_hdr("cust_a"),
        json={"outcome": "succeeded"},
    )
    assert exp_pay.status_code == 409 and exp_pay.json()["error"]["code"] == "RESERVATION_EXPIRED"

    # Reservation freed cleanly back to 0 reserved
    with SessionTesting() as db:  # type: ignore[operator]
        bal_oil = db.get(InventoryBalance, uuid.UUID(str(phase5_env["bal_oil_good_id"])))
        assert bal_oil is not None and bal_oil.qty_reserved == 0


def test_cancel_after_picking_releases_stock_and_blocks_pack_or_dispatch(
    phase5_env: dict[str, object],
) -> None:
    client: TestClient = phase5_env["client"]  # type: ignore[assignment]
    SessionTesting = phase5_env["SessionTesting"]
    wh_mdu_id = str(phase5_env["wh_mdu_id"])
    addr_a_id = str(phase5_env["addr_a_id"])
    listing_oil_id = str(phase5_env["listing_oil_id"])

    client.post("/api/v1/cart/items", headers=_hdr("cust_a"), json={"listing_id": listing_oil_id, "quantity": 2})
    chk = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-cancel-picked-1"}),
        json={"address_id": addr_a_id},
    )
    assert chk.status_code == 201
    order_id = chk.json()["order_id"]

    assert (
        client.post(
            f"/api/v1/payments/{order_id}/confirm",
            headers=_hdr("cust_a"),
            json={"outcome": "succeeded"},
        ).status_code
        == 200
    )

    task_id = client.get(f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks", headers=_hdr("staff_mdu")).json()[0]["id"]
    assert client.post(f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks/{task_id}/claim", headers=_hdr("staff_mdu")).status_code == 200
    picked_shp = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks/{task_id}/complete-pick",
        headers=_hdr("staff_mdu"),
    )
    assert picked_shp.status_code == 200
    shipment_id = picked_shp.json()["id"]

    # Cancel order AFTER picking (before packing/dispatch)
    cancelled = client.post(
        f"/api/v1/orders/{order_id}/cancel",
        headers=_hdr("cust_a"),
        json={"reason": "Customer changed mind after picking"},
    )
    assert cancelled.status_code == 200
    c_json = cancelled.json()
    assert c_json["status"] == "cancelled"
    assert c_json["shipments"][0]["status"] == "cancelled"
    assert c_json["shipments"][0]["tracking_events"][-1]["status"] == "cancelled"

    # Subsequent packing is cleanly rejected on cancelled shipment/order
    assert (
        client.post(
            f"/api/v1/warehouse/{wh_mdu_id}/shipments/{shipment_id}/pack",
            headers=_hdr("staff_mdu"),
            json={"package_weight_grams": 500},
        ).status_code
        == 409
    )

    # Stock reservation completely released (qty_on_hand untouched at 2, qty_reserved back to 0)
    with SessionTesting() as db:  # type: ignore[operator]
        bal_oil = db.get(InventoryBalance, uuid.UUID(str(phase5_env["bal_oil_good_id"])))
        assert bal_oil is not None and bal_oil.qty_on_hand == 2 and bal_oil.qty_reserved == 0


def test_checkout_sweeps_expired_unpaid_order_before_allocating_last_units(
    phase5_env: dict[str, object],
) -> None:
    client: TestClient = phase5_env["client"]  # type: ignore[assignment]
    SessionTesting = phase5_env["SessionTesting"]
    addr_a_id = str(phase5_env["addr_a_id"])
    addr_b_id = str(phase5_env["addr_b_id"])
    listing_oil_id = str(phase5_env["listing_oil_id"])

    # Cust A checks out all 2 available oil units and leaves order pending
    client.post("/api/v1/cart/items", headers=_hdr("cust_a"), json={"listing_id": listing_oil_id, "quantity": 2})
    ord_a = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-stale-swept-a"}),
        json={"address_id": addr_a_id},
    )
    assert ord_a.status_code == 201
    ord_a_id = ord_a.json()["order_id"]

    # Expire Order A's reservation TTL
    with SessionTesting() as db:  # type: ignore[operator]
        res_row = db.scalar(select(StockReservation).where(StockReservation.order_id == uuid.UUID(ord_a_id)))
        assert res_row is not None
        res_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=2)
        db.commit()

    # Cust B checks out the exact same 2 oil units -> automatically sweeps Order A cleanly and allocates Cust B
    client.post("/api/v1/cart/items", headers=_hdr("cust_b"), json={"listing_id": listing_oil_id, "quantity": 2})
    ord_b = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_b", {"Idempotency-Key": "key-stale-swept-b"}),
        json={"address_id": addr_b_id},
    )
    assert ord_b.status_code == 201

    detail_a = client.get(f"/api/v1/orders/{ord_a_id}", headers=_hdr("cust_a")).json()
    assert detail_a["status"] == "payment_failed"
    assert detail_a["items"][0]["fulfilment_status"] == "cancelled"


def test_multi_warehouse_partial_and_full_dispatch_consistency(
    phase5_env: dict[str, object],
) -> None:
    client: TestClient = phase5_env["client"]  # type: ignore[assignment]
    SessionTesting = phase5_env["SessionTesting"]
    wh_mdu_id = str(phase5_env["wh_mdu_id"])
    wh_cbe_id = str(phase5_env["wh_cbe_id"])
    addr_a_id = str(phase5_env["addr_a_id"])
    listing_spice_id = str(phase5_env["listing_spice_id"])

    # Configure Coimbatore as priority-2 backup warehouse for Madurai district & stock 3 units of Spice in CBE
    with SessionTesting() as db:  # type: ignore[operator]
        pin_mdu = db.scalar(select(Pincode).where(Pincode.code == "625001"))
        bin_cbe = db.scalar(select(WarehouseBin).where(WarehouseBin.bin_code == "CBE-A01"))
        listing_spice = db.get(SellerListing, uuid.UUID(listing_spice_id))
        assert pin_mdu is not None and bin_cbe is not None and listing_spice is not None

        db.add(
            WarehouseServiceability(
                warehouse_id=uuid.UUID(wh_cbe_id),
                district_id=pin_mdu.district_id,
                priority=2,
                estimated_delivery_days=2,
                base_shipping_fee=Decimal("40.00"),
                is_active=True,
            )
        )
        lot_cbe = InventoryLot(
            lot_number="LOT-SPICE-CBE",
            seller_id=listing_spice.seller_id,
            variant_id=listing_spice.variant_id,
            warehouse_id=uuid.UUID(wh_cbe_id),
            expiry_date=date.today() + timedelta(days=150),
            qc_status="passed",
        )
        db.add(lot_cbe)
        db.flush()
        bal_cbe = InventoryBalance(
            seller_id=listing_spice.seller_id,
            variant_id=listing_spice.variant_id,
            warehouse_id=uuid.UUID(wh_cbe_id),
            bin_id=bin_cbe.id,
            lot_id=lot_cbe.id,
            qty_on_hand=3,
            qty_reserved=0,
        )
        db.add(bal_cbe)
        db.commit()
        bal_cbe_id = str(bal_cbe.id)

    # Order 7 units of Spice -> allocates 5 from MDU (prio 1) + 2 from CBE (prio 2), shipping = 30 + 40 = 70
    client.post("/api/v1/cart/items", headers=_hdr("cust_a"), json={"listing_id": listing_spice_id, "quantity": 7})
    chk = client.post(
        "/api/v1/orders/checkout",
        headers=_hdr("cust_a", {"Idempotency-Key": "key-multi-wh-01"}),
        json={"address_id": addr_a_id},
    )
    assert chk.status_code == 201 and chk.json()["shipping_amount"] == "70.00"
    order_id = chk.json()["order_id"]

    assert (
        client.post(
            f"/api/v1/payments/{order_id}/confirm",
            headers=_hdr("cust_a"),
            json={"outcome": "succeeded"},
        ).status_code
        == 200
    )

    mdu_task = client.get(f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks", headers=_hdr("staff_mdu")).json()[0]
    cbe_task = client.get(f"/api/v1/warehouse/{wh_cbe_id}/pick-tasks", headers=_hdr("staff_cbe")).json()[0]
    assert mdu_task["items"][0]["qty_to_pick"] == 5
    assert cbe_task["items"][0]["qty_to_pick"] == 2

    # Dispatch Madurai portion ONLY first -> Order becomes 'partially_shipped'; CBE stock stays reserved
    assert client.post(f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks/{mdu_task['id']}/claim", headers=_hdr("staff_mdu")).status_code == 200
    mdu_shp = client.post(f"/api/v1/warehouse/{wh_mdu_id}/pick-tasks/{mdu_task['id']}/complete-pick", headers=_hdr("staff_mdu")).json()
    assert client.post(f"/api/v1/warehouse/{wh_mdu_id}/shipments/{mdu_shp['id']}/pack", headers=_hdr("staff_mdu"), json={"package_weight_grams": 2800}).status_code == 200
    mdu_disp = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/shipments/{mdu_shp['id']}/dispatch",
        headers=_hdr("staff_mdu"),
        json={"carrier_name": "KPN", "awb_tracking_number": "AWB-MDU-7"},
    )
    assert mdu_disp.status_code == 200 and mdu_disp.json()["order_status"] == "partially_shipped"

    # Cancellation MUST be blocked once first parcel dispatched
    assert client.post(f"/api/v1/orders/{order_id}/cancel", headers=_hdr("cust_a")).status_code == 409

    # OrderItem must NOT prematurely mark 'shipped' until CBE dispatches
    mid_detail = client.get(f"/api/v1/orders/{order_id}", headers=_hdr("cust_a")).json()
    assert mid_detail["items"][0]["fulfilment_status"] != "shipped"

    # Dispatch Coimbatore portion -> Order completes transition to 'shipped' & both balances reconciled
    assert client.post(f"/api/v1/warehouse/{wh_cbe_id}/pick-tasks/{cbe_task['id']}/claim", headers=_hdr("staff_cbe")).status_code == 200
    cbe_shp = client.post(f"/api/v1/warehouse/{wh_cbe_id}/pick-tasks/{cbe_task['id']}/complete-pick", headers=_hdr("staff_cbe")).json()
    assert client.post(f"/api/v1/warehouse/{wh_cbe_id}/shipments/{cbe_shp['id']}/pack", headers=_hdr("staff_cbe"), json={"package_weight_grams": 1200}).status_code == 200
    cbe_disp = client.post(
        f"/api/v1/warehouse/{wh_cbe_id}/shipments/{cbe_shp['id']}/dispatch",
        headers=_hdr("staff_cbe"),
        json={"carrier_name": "ST Courier", "awb_tracking_number": "AWB-CBE-7"},
    )
    assert cbe_disp.status_code == 200 and cbe_disp.json()["order_status"] == "shipped"

    final_detail = client.get(f"/api/v1/orders/{order_id}", headers=_hdr("cust_a")).json()
    assert final_detail["items"][0]["fulfilment_status"] == "shipped"
    assert len(final_detail["shipments"]) == 2

    with SessionTesting() as db:  # type: ignore[operator]
        bal_mdu = db.get(InventoryBalance, uuid.UUID(str(phase5_env["bal_spice_good_id"])))
        bal_cbe = db.get(InventoryBalance, uuid.UUID(bal_cbe_id))
        assert bal_mdu is not None and bal_mdu.qty_on_hand == 0 and bal_mdu.qty_reserved == 0
        assert bal_cbe is not None and bal_cbe.qty_on_hand == 1 and bal_cbe.qty_reserved == 0


@pytest.mark.skipif(
    not os.getenv("TEST_POSTGRES_URL"),
    reason="PostgreSQL row-lock concurrency test requires local TEST_POSTGRES_URL.",
)
def test_postgres_concurrent_last_unit_checkout() -> None:
    pg_url = os.environ["TEST_POSTGRES_URL"]
    engine = create_engine(pg_url, pool_pre_ping=True)
    SessionPG = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)

    # Validates SELECT ... FOR UPDATE contention across two concurrent checkout requests on 1 unit.
    with SessionPG() as db:
        st = State(id=uuid.uuid4(), code="PG", name="PG State", gst_state_code="99", is_launch_active=True)
        dist = District(id=uuid.uuid4(), state_id=st.id, name="PG Dist", code="PG-01", is_active=True)
        pin = Pincode(id=uuid.uuid4(), code="699999", district_id=dist.id, locality_name="PG Pin", is_serviceable=True)
        db.add_all([st, dist, pin])
        db.flush()
        wh = Warehouse(id=uuid.uuid4(), code="PG-WH-01", name="PG Hub", address_line1="PG", city="Madurai", pincode_id=pin.id, is_active=True)
        db.add(wh)
        db.flush()
        zone = WarehouseZone(warehouse_id=wh.id, code="STR", name="Storage", zone_type="storage", is_active=True)
        db.add(zone)
        db.flush()
        wbin = WarehouseBin(warehouse_id=wh.id, zone_id=zone.id, bin_code="PG-A01", is_pickable=True, is_active=True)
        db.add(wbin)
        db.add(WarehouseServiceability(warehouse_id=wh.id, district_id=dist.id, priority=1, estimated_delivery_days=1, base_shipping_fee="10.00", is_active=True))
        cat = Category(id=uuid.uuid4(), name="PG Cat", slug=f"pg-cat-{uuid.uuid4().hex[:6]}", default_gst_rate="5.00", default_commission_rate="8.00", is_active=True)
        db.add(cat)
        u1, u2, us = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        db.add_all([
            UserProfile(id=u1, full_name="PG Cust 1", email=f"{u1}@pg.test", is_active=True),
            UserProfile(id=u2, full_name="PG Cust 2", email=f"{u2}@pg.test", is_active=True),
            UserProfile(id=us, full_name="PG Seller", email=f"{us}@pg.test", is_active=True),
        ])
        db.flush()
        db.add_all([
            UserRole(user_id=u1, role="customer", is_active=True),
            UserRole(user_id=u2, role="customer", is_active=True),
            UserRole(user_id=us, role="seller", is_active=True),
        ])
        a1 = UserAddress(id=uuid.uuid4(), user_id=u1, label="H", recipient_name="C1", recipient_phone="+919000000001", address_line1="Addr 1", city_or_village="PG", pincode_id=pin.id, is_default=True)
        a2 = UserAddress(id=uuid.uuid4(), user_id=u2, label="H", recipient_name="C2", recipient_phone="+919000000002", address_line1="Addr 2", city_or_village="PG", pincode_id=pin.id, is_default=True)
        db.add_all([a1, a2])
        seller = Seller(id=uuid.uuid4(), user_id=us, business_name="PG Seller", legal_name="PG Legal", seller_type="fpo_cooperative", pan_number="ABCDE1234F", bank_account_holder="PG", bank_account_number_last4="0000", bank_account_number_encrypted="enc", bank_ifsc_code="SBIN0000001", origin_address="PG", origin_pincode_id=pin.id, onboarding_status="approved")
        db.add(seller)
        db.flush()
        prod = CatalogProduct(id=uuid.uuid4(), category_id=cat.id, title="PG Spice", slug=f"pg-spice-{uuid.uuid4().hex[:6]}", description="PG", hsn_code="09103030", gst_rate="5.00", moderation_status="approved", is_active=True)
        db.add(prod)
        db.flush()
        var = ProductVariant(id=uuid.uuid4(), catalog_product_id=prod.id, sku_code=f"PG-{uuid.uuid4().hex[:6]}", variant_label="1kg", unit_of_measure="kg", net_quantity=1, gross_weight_grams=1000, is_active=True)
        db.add(var)
        db.flush()
        lst = SellerListing(id=uuid.uuid4(), seller_id=seller.id, variant_id=var.id, mrp="100.00", selling_price="90.00", min_order_qty=1, max_order_qty=5, approval_status="approved", is_active=True)
        db.add(lst)
        db.flush()
        lot = InventoryLot(lot_number=f"PGLOT-{uuid.uuid4().hex[:6]}", seller_id=seller.id, variant_id=var.id, warehouse_id=wh.id, qc_status="passed")
        db.add(lot)
        db.flush()
        bal = InventoryBalance(seller_id=seller.id, variant_id=var.id, warehouse_id=wh.id, bin_id=wbin.id, lot_id=lot.id, qty_on_hand=1, qty_reserved=0)
        db.add(bal)
        db.commit()

        tokens = {
            "c1": AuthenticatedToken(user_id=u1, email=f"{u1}@pg.test", claims={}),
            "c2": AuthenticatedToken(user_id=u2, email=f"{u2}@pg.test", claims={}),
        }
        app = create_app()

        def override_pg_db() -> Generator[Session, None, None]:
            session = SessionPG()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_pg_db
        app.dependency_overrides[get_jwt_verifier] = lambda: Phase5TokenVerifier(tokens)
        with TestClient(app) as client:
            client.post("/api/v1/cart/items", headers=_hdr("c1"), json={"listing_id": str(lst.id), "quantity": 1})
            client.post("/api/v1/cart/items", headers=_hdr("c2"), json={"listing_id": str(lst.id), "quantity": 1})

            def _do_chk(tok: str, addr_id: str, key: str) -> int:
                return client.post(
                    "/api/v1/orders/checkout",
                    headers=_hdr(tok, {"Idempotency-Key": key}),
                    json={"address_id": addr_id},
                ).status_code

            with ThreadPoolExecutor(max_workers=2) as pool:
                f1 = pool.submit(_do_chk, "c1", str(a1.id), f"pg-k1-{uuid.uuid4().hex}")
                f2 = pool.submit(_do_chk, "c2", str(a2.id), f"pg-k2-{uuid.uuid4().hex}")
                statuses = sorted([f1.result(), f2.result()])
            assert statuses == [201, 409]
