"""Phase 4 tests for warehouse inbound receiving, inventory balances, isolation, ledger, and catalog availability."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from datetime import date, timedelta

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
    InventoryMovement,
    Pincode,
    ProductVariant,
    Seller,
    SellerListing,
    State,
    UserProfile,
    UserRole,
    Warehouse,
    WarehouseBin,
    WarehouseServiceability,
    WarehouseStaffAssignment,
    WarehouseZone,
)


class Phase4TokenVerifier:
    def __init__(self, tokens: dict[str, AuthenticatedToken]) -> None:
        self.tokens = tokens

    def verify_token(self, token: str) -> AuthenticatedToken:
        if token not in self.tokens:
            raise AppException(401, "AUTH_TOKEN_INVALID", "Invalid token.")
        return self.tokens[token]


@pytest.fixture
def phase4_env() -> Generator[dict[str, object], None, None]:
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
    db.add_all([tn, mdu, cbe])
    db.flush()

    pin_mdu = Pincode(id=uuid.uuid4(), code="625001", district_id=mdu.id, locality_name="Madurai Center", is_serviceable=True)
    pin_cbe = Pincode(id=uuid.uuid4(), code="641001", district_id=cbe.id, locality_name="Coimbatore Town", is_serviceable=True)
    db.add_all([pin_mdu, pin_cbe])
    db.flush()

    wh_mdu = Warehouse(
        id=uuid.uuid4(),
        code="TN-MDU-01",
        name="Madurai Southern Hub",
        address_line1="Internal Plot 7",
        city="Madurai",
        pincode_id=pin_mdu.id,
        contact_phone="+914520000103",
        is_active=True,
    )
    wh_cbe = Warehouse(
        id=uuid.uuid4(),
        code="TN-CBE-01",
        name="Coimbatore Western Hub",
        address_line1="Internal Plot 9",
        city="Coimbatore",
        pincode_id=pin_cbe.id,
        contact_phone="+914220000102",
        is_active=True,
    )
    wh_inactive = Warehouse(
        id=uuid.uuid4(),
        code="TN-OLD-01",
        name="Decommissioned Hub",
        address_line1="Old St",
        city="Salem",
        pincode_id=pin_cbe.id,
        is_active=False,
    )
    db.add_all([wh_mdu, wh_cbe, wh_inactive])
    db.flush()

    zone_mdu_rcv = WarehouseZone(warehouse_id=wh_mdu.id, code="RCV-01", name="Receiving", zone_type="receiving", is_active=True)
    zone_mdu_str = WarehouseZone(warehouse_id=wh_mdu.id, code="STR-01", name="Storage", zone_type="storage", is_active=True)
    zone_mdu_qrn = WarehouseZone(warehouse_id=wh_mdu.id, code="QRN-01", name="Quarantine", zone_type="quarantine", is_active=True)
    zone_cbe_str = WarehouseZone(warehouse_id=wh_cbe.id, code="STR-01", name="Storage", zone_type="storage", is_active=True)
    db.add_all([zone_mdu_rcv, zone_mdu_str, zone_mdu_qrn, zone_cbe_str])
    db.flush()

    bin_mdu_rcv = WarehouseBin(warehouse_id=wh_mdu.id, zone_id=zone_mdu_rcv.id, bin_code="RCV-D01", is_pickable=False, is_active=True)
    bin_mdu_str = WarehouseBin(warehouse_id=wh_mdu.id, zone_id=zone_mdu_str.id, bin_code="STR-A01", is_pickable=True, is_active=True)
    bin_mdu_qrn = WarehouseBin(warehouse_id=wh_mdu.id, zone_id=zone_mdu_qrn.id, bin_code="QRN-Q01", is_pickable=False, is_active=True)
    bin_cbe_str = WarehouseBin(warehouse_id=wh_cbe.id, zone_id=zone_cbe_str.id, bin_code="CBE-A01", is_pickable=True, is_active=True)
    db.add_all([bin_mdu_rcv, bin_mdu_str, bin_mdu_qrn, bin_cbe_str])

    db.add_all([
        WarehouseServiceability(
            warehouse_id=wh_mdu.id, district_id=mdu.id, priority=1, estimated_delivery_days=1, base_shipping_fee="30.00", is_active=True
        ),
        WarehouseServiceability(
            warehouse_id=wh_cbe.id, district_id=cbe.id, priority=1, estimated_delivery_days=2, base_shipping_fee="35.00", is_active=True
        ),
    ])

    cat = Category(
        id=uuid.uuid4(),
        name="Spices & Condiments",
        slug="spices-condiments",
        default_gst_rate="5.00",
        default_commission_rate="8.00",
        is_active=True,
    )
    db.add(cat)
    db.flush()

    cust_uid = uuid.uuid4()
    seller_a_uid = uuid.uuid4()
    seller_b_uid = uuid.uuid4()
    staff_mdu_uid = uuid.uuid4()
    staff_cbe_uid = uuid.uuid4()
    admin_uid = uuid.uuid4()

    db.add_all([
        UserProfile(id=cust_uid, full_name="Buyer", email="buyer@example.in", is_active=True),
        UserProfile(id=seller_a_uid, full_name="Seller A", email="sa@example.in", is_active=True),
        UserProfile(id=seller_b_uid, full_name="Seller B", email="sb@example.in", is_active=True),
        UserProfile(id=staff_mdu_uid, full_name="Madurai Ops", email="mdu@example.in", is_active=True),
        UserProfile(id=staff_cbe_uid, full_name="Coimbatore Ops", email="cbe@example.in", is_active=True),
        UserProfile(id=admin_uid, full_name="Admin", email="admin@example.in", is_active=True),
    ])
    db.flush()

    db.add_all([
        UserRole(user_id=cust_uid, role="customer", is_active=True),
        UserRole(user_id=seller_a_uid, role="customer", is_active=True),
        UserRole(user_id=seller_a_uid, role="seller", is_active=True),
        UserRole(user_id=seller_b_uid, role="customer", is_active=True),
        UserRole(user_id=seller_b_uid, role="seller", is_active=True),
        UserRole(user_id=staff_mdu_uid, role="warehouse_staff", is_active=True),
        UserRole(user_id=staff_cbe_uid, role="warehouse_staff", is_active=True),
        UserRole(user_id=admin_uid, role="admin", is_active=True),
    ])

    db.add_all([
        WarehouseStaffAssignment(user_id=staff_mdu_uid, warehouse_id=wh_mdu.id, is_active=True),
        WarehouseStaffAssignment(user_id=staff_cbe_uid, warehouse_id=wh_cbe.id, is_active=True),
    ])

    seller_a = Seller(
        id=uuid.uuid4(),
        user_id=seller_a_uid,
        business_name="Madurai Agro FPO",
        legal_name="Madurai Agro",
        seller_type="fpo_cooperative",
        pan_number="ABCDE1234F",
        bank_account_holder="Madurai Agro",
        bank_account_number_last4="1111",
        bank_account_number_encrypted="enc",
        bank_ifsc_code="SBIN0001111",
        origin_address="Mattuthavani",
        origin_pincode_id=pin_mdu.id,
        onboarding_status="approved",
    )
    seller_b = Seller(
        id=uuid.uuid4(),
        user_id=seller_b_uid,
        business_name="Kovai Honey SHG",
        legal_name="Kovai Honey",
        seller_type="shg_collective",
        pan_number="FGHIJ5678K",
        bank_account_holder="Kovai Honey",
        bank_account_number_last4="2222",
        bank_account_number_encrypted="enc",
        bank_ifsc_code="SBIN0002222",
        origin_address="RS Puram",
        origin_pincode_id=pin_cbe.id,
        onboarding_status="approved",
    )
    db.add_all([seller_a, seller_b])
    db.flush()

    prod_turmeric = CatalogProduct(
        id=uuid.uuid4(),
        category_id=cat.id,
        title="Madurai Pure Turmeric",
        slug="madurai-pure-turmeric",
        description="Sun-dried turmeric powder.",
        hsn_code="09103030",
        gst_rate="5.00",
        origin_district_id=mdu.id,
        attributes={},
        moderation_status="approved",
        is_active=True,
    )
    prod_ghee = CatalogProduct(
        id=uuid.uuid4(),
        category_id=cat.id,
        title="Farm A2 Ghee",
        slug="farm-a2-ghee",
        description="Cultured farm ghee requiring expiry tracking.",
        hsn_code="04059020",
        gst_rate="12.00",
        origin_district_id=mdu.id,
        attributes={"requires_expiry": True},
        moderation_status="approved",
        is_active=True,
    )
    db.add_all([prod_turmeric, prod_ghee])
    db.flush()

    var_turmeric = ProductVariant(
        id=uuid.uuid4(),
        catalog_product_id=prod_turmeric.id,
        sku_code="TURM-MDU-500G",
        variant_label="500g Pack",
        unit_of_measure="g",
        net_quantity=500,
        gross_weight_grams=540,
        is_active=True,
    )
    var_ghee = ProductVariant(
        id=uuid.uuid4(),
        catalog_product_id=prod_ghee.id,
        sku_code="GHEE-A2-500ML",
        variant_label="500ml Jar",
        unit_of_measure="ml",
        net_quantity=500,
        gross_weight_grams=650,
        is_active=True,
    )
    db.add_all([var_turmeric, var_ghee])
    db.flush()

    listing_a = SellerListing(
        id=uuid.uuid4(),
        seller_id=seller_a.id,
        variant_id=var_turmeric.id,
        mrp="250.00",
        selling_price="210.00",
        min_order_qty=1,
        max_order_qty=20,
        approval_status="approved",
        is_active=True,
    )
    listing_b = SellerListing(
        id=uuid.uuid4(),
        seller_id=seller_b.id,
        variant_id=var_turmeric.id,
        mrp="260.00",
        selling_price="230.00",
        min_order_qty=1,
        max_order_qty=20,
        approval_status="approved",
        is_active=True,
    )
    db.add_all([listing_a, listing_b])
    db.commit()

    ids = {
        "wh_mdu_id": str(wh_mdu.id),
        "wh_cbe_id": str(wh_cbe.id),
        "bin_mdu_rcv_id": str(bin_mdu_rcv.id),
        "bin_mdu_str_id": str(bin_mdu_str.id),
        "bin_mdu_qrn_id": str(bin_mdu_qrn.id),
        "bin_cbe_str_id": str(bin_cbe_str.id),
        "zone_mdu_str_id": str(zone_mdu_str.id),
        "var_turmeric_id": str(var_turmeric.id),
        "var_ghee_id": str(var_ghee.id),
        "listing_a_id": str(listing_a.id),
        "seller_a_id": str(seller_a.id),
        "seller_b_id": str(seller_b.id),
        "product_slug": prod_turmeric.slug,
    }
    db.close()

    tokens = {
        "buyer": AuthenticatedToken(user_id=cust_uid, email="buyer@example.in", claims={}),
        "seller_a": AuthenticatedToken(user_id=seller_a_uid, email="sa@example.in", claims={}),
        "seller_b": AuthenticatedToken(user_id=seller_b_uid, email="sb@example.in", claims={}),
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
    app.dependency_overrides[get_jwt_verifier] = lambda: Phase4TokenVerifier(tokens)

    with TestClient(app) as client:
        yield {
            "client": client,
            "SessionTesting": SessionTesting,
            **ids,
        }


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def test_inbound_receiving_catalog_availability_and_ledger(phase4_env: dict[str, object]) -> None:
    client: TestClient = phase4_env["client"]  # type: ignore[assignment]
    SessionTesting = phase4_env["SessionTesting"]
    wh_mdu_id = str(phase4_env["wh_mdu_id"])
    wh_cbe_id = str(phase4_env["wh_cbe_id"])
    bin_mdu_rcv_id = str(phase4_env["bin_mdu_rcv_id"])
    bin_mdu_str_id = str(phase4_env["bin_mdu_str_id"])
    bin_mdu_qrn_id = str(phase4_env["bin_mdu_qrn_id"])
    var_turmeric_id = str(phase4_env["var_turmeric_id"])
    product_slug = str(phase4_env["product_slug"])

    # Seller restricted hub list excludes inactive hubs and omits contact_phone/address_line1
    hubs_res = client.get("/api/v1/seller/warehouses", headers=_hdr("seller_a"))
    assert hubs_res.status_code == 200
    hubs = hubs_res.json()
    assert {h["code"] for h in hubs} == {"TN-MDU-01", "TN-CBE-01"}
    assert "contact_phone" not in hubs[0] and "address_line1" not in hubs[0]

    # Initially catalog shows 0 available stock for Turmeric
    pre_prod = client.get(f"/api/v1/catalog/products/{product_slug}?pincode=625001")
    assert pre_prod.status_code == 200
    assert pre_prod.json()["variants"][0]["offers"][0]["available_qty"] == 0

    # Seller A creates draft ASN for Madurai and submits it
    asn_res = client.post(
        "/api/v1/seller/inbound-shipments",
        headers=_hdr("seller_a"),
        json={
            "warehouse_id": wh_mdu_id,
            "carrier_name": "TN Agro Freight",
            "submit_immediately": False,
            "items": [{"variant_id": var_turmeric_id, "expected_qty": 12, "seller_batch_code": "MDU-B1"}],
        },
    )
    assert asn_res.status_code == 201 and asn_res.json()["status"] == "draft"
    asn_id = asn_res.json()["id"]
    asn_item_id = asn_res.json()["items"][0]["id"]

    # Seller B cannot submit Seller A's draft ASN
    assert (
        client.post(f"/api/v1/seller/inbound-shipments/{asn_id}/submit", headers=_hdr("seller_b")).status_code
        == 403
    )

    # Confirming unsubmitted draft fails cleanly and keeps catalog stock at 0
    draft_rcv = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inbound-shipments/{asn_id}/receive",
        headers=_hdr("staff_mdu"),
        json={
            "items": [
                {
                    "inbound_item_id": asn_item_id,
                    "received_good_qty": 10,
                    "received_damaged_qty": 2,
                    "target_bin_id": bin_mdu_str_id,
                }
            ]
        },
    )
    assert draft_rcv.status_code == 409 and draft_rcv.json()["error"]["code"] == "INVALID_INBOUND_STATUS"

    # Submit ASN and mark arrived: stock MUST STILL be 0 until receiving is confirmed
    assert (
        client.post(f"/api/v1/seller/inbound-shipments/{asn_id}/submit", headers=_hdr("seller_a")).status_code
        == 200
    )
    assert (
        client.post(f"/api/v1/warehouse/{wh_mdu_id}/inbound-shipments/{asn_id}/arrive", headers=_hdr("staff_mdu")).status_code
        == 200
    )
    pre_confirm_prod = client.get(f"/api/v1/catalog/products/{product_slug}?pincode=625001")
    assert pre_confirm_prod.json()["variants"][0]["offers"][0]["available_qty"] == 0

    # Seller B also ships 5 units to Coimbatore (to test seller isolation)
    asn_b_res = client.post(
        "/api/v1/seller/inbound-shipments",
        headers=_hdr("seller_b"),
        json={
            "warehouse_id": wh_cbe_id,
            "submit_immediately": True,
            "items": [{"variant_id": var_turmeric_id, "expected_qty": 5}],
        },
    )
    assert asn_b_res.status_code == 201
    asn_b_id = asn_b_res.json()["id"]
    asn_b_item_id = asn_b_res.json()["items"][0]["id"]

    # First receive Seller A's shipment into non-pickable receiving bin (good=10, damaged=2 in quarantine)
    recv_res = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inbound-shipments/{asn_id}/receive",
        headers=_hdr("staff_mdu"),
        json={
            "notes": "2 packets torn in transit",
            "items": [
                {
                    "inbound_item_id": asn_item_id,
                    "received_good_qty": 10,
                    "received_damaged_qty": 2,
                    "target_bin_id": bin_mdu_rcv_id,
                    "quarantine_bin_id": bin_mdu_qrn_id,
                    "expiry_date": (date.today() + timedelta(days=120)).isoformat(),
                    "inspection_notes": "Sealed jars intact",
                }
            ],
        },
    )
    assert recv_res.status_code == 200
    assert recv_res.json()["status"] == "received_complete"
    assert recv_res.json()["items"][0]["received_good_qty"] == 10
    assert recv_res.json()["items"][0]["received_damaged_qty"] == 2

    # Duplicate receipt confirmation MUST be blocked with 409 without changing balances
    dup_recv = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inbound-shipments/{asn_id}/receive",
        headers=_hdr("staff_mdu"),
        json={
            "items": [
                {
                    "inbound_item_id": asn_item_id,
                    "received_good_qty": 10,
                    "received_damaged_qty": 0,
                    "target_bin_id": bin_mdu_str_id,
                }
            ]
        },
    )
    assert dup_recv.status_code == 409 and dup_recv.json()["error"]["code"] == "DUPLICATE_INBOUND_RECEIPT"

    # Stock in non-pickable RCV bin is not yet customer-sellable until putaway into STR bin
    wh_inv = client.get(f"/api/v1/warehouse/{wh_mdu_id}/inventory", headers=_hdr("staff_mdu"))
    assert wh_inv.status_code == 200
    assert wh_inv.json()["summary"]["total_on_hand"] == 12
    assert wh_inv.json()["summary"]["sellable_available"] == 0

    good_bal = next(r for r in wh_inv.json()["items"] if r["qc_status"] == "passed")
    dmg_bal = next(r for r in wh_inv.json()["items"] if r["qc_status"] == "damaged")
    assert good_bal["qty_on_hand"] == 10 and dmg_bal["qty_on_hand"] == 2

    # Putaway the 10 passed units into pickable STR-A01 bin
    putaway = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inventory/transfer",
        headers=_hdr("staff_mdu"),
        json={
            "source_balance_id": good_bal["id"],
            "destination_bin_id": bin_mdu_str_id,
            "quantity": 10,
            "movement_kind": "putaway",
            "reason": "Move to pickable rack",
        },
    )
    assert putaway.status_code == 200
    assert putaway.json()["is_sellable"] is True
    assert putaway.json()["available_qty"] == 10

    # Damaged stock in quarantine never becomes customer-sellable even after putaway of good stock
    post_prod = client.get(f"/api/v1/catalog/products/{product_slug}?pincode=625001")
    assert post_prod.status_code == 200
    offers = post_prod.json()["variants"][0]["offers"]
    assert offers[0]["seller_id"] == phase4_env["seller_a_id"]
    assert offers[0]["available_qty"] == 10

    # Storefront product card reflects exactly 10 available for pincode 625001
    cards = client.get("/api/v1/catalog/products?pincode=625001&in_stock_only=true")
    assert cards.status_code == 200 and cards.json()["items"][0]["total_available_qty"] == 10

    # Cycle count adjustment (-2) and verify audit ledger + updated catalog stock (8)
    str_bal_id = putaway.json()["id"]
    adj = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inventory/adjust",
        headers=_hdr("staff_mdu"),
        json={
            "inventory_balance_id": str_bal_id,
            "qty_delta": -2,
            "adjustment_type": "cycle_count_adjustment",
            "reason": "Cycle count recount",
        },
    )
    assert adj.status_code == 200 and adj.json()["qty_on_hand"] == 8

    # Verify audit movements preserve complete history
    movs = client.get(f"/api/v1/warehouse/{wh_mdu_id}/inventory/movements", headers=_hdr("staff_mdu"))
    assert movs.status_code == 200
    mov_types = [m["movement_type"] for m in movs.json()]
    assert "inbound_receive" in mov_types
    assert "putaway_out" in mov_types and "putaway_in" in mov_types
    assert "cycle_count_adjustment" in mov_types

    # Catalog & cart read 8 units available
    updated_detail = client.get(f"/api/v1/catalog/products/{product_slug}?pincode=625001")
    assert updated_detail.json()["variants"][0]["offers"][0]["available_qty"] == 8
    cart_res = client.post(
        "/api/v1/cart/items?pincode=625001",
        headers=_hdr("buyer"),
        json={"listing_id": str(phase4_env["listing_a_id"]), "quantity": 3},
    )
    assert cart_res.status_code == 201 and cart_res.json()["items"][0]["available_qty"] == 8

    # Check Seller inventory isolation: Seller A sees only Madurai Agro balances; Seller B has 0 yet
    sa_inv = client.get("/api/v1/seller/inventory", headers=_hdr("seller_a"))
    assert sa_inv.status_code == 200
    assert {r["seller_id"] for r in sa_inv.json()["items"]} == {phase4_env["seller_a_id"]}
    assert sa_inv.json()["summary"]["sellable_available"] == 8

    sb_inv = client.get("/api/v1/seller/inventory", headers=_hdr("seller_b"))
    assert sb_inv.status_code == 200 and sb_inv.json()["items"] == []

    # Receive Seller B stock in Coimbatore; Seller A must still NEVER see Seller B's stock
    assert (
        client.post(
            f"/api/v1/warehouse/{wh_cbe_id}/inbound-shipments/{asn_b_id}/receive",
            headers=_hdr("staff_cbe"),
            json={
                "items": [
                    {
                        "inbound_item_id": asn_b_item_id,
                        "received_good_qty": 5,
                        "received_damaged_qty": 0,
                        "target_bin_id": str(phase4_env["bin_cbe_str_id"]),
                    }
                ]
            },
        ).status_code
        == 200
    )
    sa_inv_after = client.get("/api/v1/seller/inventory", headers=_hdr("seller_a"))
    sb_inv_after = client.get("/api/v1/seller/inventory", headers=_hdr("seller_b"))
    assert {r["seller_id"] for r in sa_inv_after.json()["items"]} == {phase4_env["seller_a_id"]}
    assert {r["seller_id"] for r in sb_inv_after.json()["items"]} == {phase4_env["seller_b_id"]}
    assert sb_inv_after.json()["summary"]["sellable_available"] == 5

    # Verify DB ledger row count matches exact actions (2 inbound + 2 putaway + 1 adjust + 1 CBE inbound)
    with SessionTesting() as db:  # type: ignore[operator]
        total_movs = db.scalars(select(InventoryMovement)).all()
        assert len(total_movs) == 6


def test_inventory_authorization_wrong_warehouse_negative_and_expiry_guards(
    phase4_env: dict[str, object],
) -> None:
    client: TestClient = phase4_env["client"]  # type: ignore[assignment]
    SessionTesting = phase4_env["SessionTesting"]
    wh_mdu_id = str(phase4_env["wh_mdu_id"])
    wh_cbe_id = str(phase4_env["wh_cbe_id"])
    bin_mdu_str_id = str(phase4_env["bin_mdu_str_id"])
    bin_cbe_str_id = str(phase4_env["bin_cbe_str_id"])
    var_turmeric_id = str(phase4_env["var_turmeric_id"])
    var_ghee_id = str(phase4_env["var_ghee_id"])

    # Customers and Sellers cannot call warehouse endpoints
    assert client.get(f"/api/v1/warehouse/{wh_mdu_id}/inventory", headers=_hdr("buyer")).status_code == 403
    assert client.get(f"/api/v1/warehouse/{wh_mdu_id}/inventory", headers=_hdr("seller_a")).status_code == 403
    assert (
        client.post(
            f"/api/v1/warehouse/{wh_mdu_id}/inventory/adjust",
            headers=_hdr("seller_a"),
            json={"inventory_balance_id": str(uuid.uuid4()), "qty_delta": 5, "reason": "Hack"},
        ).status_code
        == 403
    )

    # Madurai staff CANNOT access Coimbatore warehouse endpoints (403)
    assert client.get(f"/api/v1/warehouse/{wh_cbe_id}/inventory", headers=_hdr("staff_mdu")).status_code == 403
    assert client.get(f"/api/v1/warehouse/{wh_cbe_id}/inbound-shipments", headers=_hdr("staff_mdu")).status_code == 403

    # Create an ASN destined for Coimbatore and verify Madurai staff cannot receive it under Madurai
    cbe_asn = client.post(
        "/api/v1/seller/inbound-shipments",
        headers=_hdr("seller_a"),
        json={
            "warehouse_id": wh_cbe_id,
            "submit_immediately": True,
            "items": [{"variant_id": var_turmeric_id, "expected_qty": 6}],
        },
    ).json()
    wrong_wh_recv = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inbound-shipments/{cbe_asn['id']}/receive",
        headers=_hdr("staff_mdu"),
        json={
            "items": [
                {
                    "inbound_item_id": cbe_asn["items"][0]["id"],
                    "received_good_qty": 6,
                    "received_damaged_qty": 0,
                    "target_bin_id": bin_mdu_str_id,
                }
            ]
        },
    )
    assert wrong_wh_recv.status_code == 403 and wrong_wh_recv.json()["error"]["code"] == "INBOUND_WAREHOUSE_MISMATCH"

    # Perishable SKU (Farm A2 Ghee: requires_expiry=True) enforces expiry date and blocks expired stock
    mdu_ghee_asn = client.post(
        "/api/v1/seller/inbound-shipments",
        headers=_hdr("seller_a"),
        json={
            "warehouse_id": wh_mdu_id,
            "submit_immediately": True,
            "items": [{"variant_id": var_ghee_id, "expected_qty": 4}],
        },
    ).json()
    no_exp = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inbound-shipments/{mdu_ghee_asn['id']}/receive",
        headers=_hdr("staff_mdu"),
        json={
            "items": [
                {
                    "inbound_item_id": mdu_ghee_asn["items"][0]["id"],
                    "received_good_qty": 4,
                    "received_damaged_qty": 0,
                    "target_bin_id": bin_mdu_str_id,
                }
            ]
        },
    )
    assert no_exp.status_code == 422 and no_exp.json()["error"]["code"] == "EXPIRY_DATE_REQUIRED"

    past_exp = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inbound-shipments/{mdu_ghee_asn['id']}/receive",
        headers=_hdr("staff_mdu"),
        json={
            "items": [
                {
                    "inbound_item_id": mdu_ghee_asn["items"][0]["id"],
                    "received_good_qty": 4,
                    "received_damaged_qty": 0,
                    "target_bin_id": bin_mdu_str_id,
                    "expiry_date": (date.today() - timedelta(days=1)).isoformat(),
                }
            ]
        },
    )
    assert past_exp.status_code == 422 and past_exp.json()["error"]["code"] == "EXPIRED_STOCK_NOT_ALLOWED"

    # Using a bin from another warehouse is rejected cleanly
    cross_bin = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inbound-shipments/{mdu_ghee_asn['id']}/receive",
        headers=_hdr("staff_mdu"),
        json={
            "items": [
                {
                    "inbound_item_id": mdu_ghee_asn["items"][0]["id"],
                    "received_good_qty": 4,
                    "received_damaged_qty": 0,
                    "target_bin_id": bin_cbe_str_id,
                    "expiry_date": (date.today() + timedelta(days=90)).isoformat(),
                }
            ]
        },
    )
    assert cross_bin.status_code == 403 and cross_bin.json()["error"]["code"] == "BIN_WAREHOUSE_MISMATCH"

    # Confirm valid perishable receipt -> 4 on hand
    ok_ghee = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inbound-shipments/{mdu_ghee_asn['id']}/receive",
        headers=_hdr("staff_mdu"),
        json={
            "items": [
                {
                    "inbound_item_id": mdu_ghee_asn["items"][0]["id"],
                    "received_good_qty": 4,
                    "received_damaged_qty": 0,
                    "target_bin_id": bin_mdu_str_id,
                    "expiry_date": (date.today() + timedelta(days=90)).isoformat(),
                }
            ]
        },
    )
    assert ok_ghee.status_code == 200

    wh_inv = client.get(f"/api/v1/warehouse/{wh_mdu_id}/inventory", headers=_hdr("staff_mdu")).json()
    bal_id = wh_inv["items"][0]["id"]

    # Negative stock prevention (-5 on qty_on_hand=4 fails and leaves stock=4)
    neg_adj = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inventory/adjust",
        headers=_hdr("staff_mdu"),
        json={
            "inventory_balance_id": bal_id,
            "qty_delta": -5,
            "adjustment_type": "cycle_count_adjustment",
            "reason": "Too big deduction",
        },
    )
    assert neg_adj.status_code == 422 and neg_adj.json()["error"]["code"] == "NEGATIVE_INVENTORY_NOT_ALLOWED"

    # Simulate 2 reserved units in DB -> cannot adjust on-hand below 2 (4 - 3 = 1 < 2)
    with SessionTesting() as db:  # type: ignore[operator]
        bal_row = db.get(InventoryBalance, uuid.UUID(bal_id))
        assert bal_row is not None
        bal_row.qty_reserved = 2
        db.commit()

    res_violation = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/inventory/adjust",
        headers=_hdr("staff_mdu"),
        json={
            "inventory_balance_id": bal_id,
            "qty_delta": -3,
            "adjustment_type": "damage_writeoff",
            "reason": "Cannot write off reserved stock",
        },
    )
    assert res_violation.status_code == 409 and res_violation.json()["error"]["code"] == "RESERVED_STOCK_VIOLATION"

    # Admin creating new bin in Madurai zone succeeds and preserves cross-warehouse isolation
    created_bin = client.post(
        f"/api/v1/warehouse/{wh_mdu_id}/bins",
        headers=_hdr("admin"),
        json={"zone_id": str(phase4_env["zone_mdu_str_id"]), "bin_code": "STR-A02", "is_pickable": True},
    )
    assert created_bin.status_code == 201 and created_bin.json()["bin_code"] == "STR-A02"
