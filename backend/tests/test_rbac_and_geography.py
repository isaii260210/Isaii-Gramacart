"""Integration tests for authentication, RBAC, customer/seller/warehouse isolation, and geography."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from decimal import Decimal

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
    District,
    Pincode,
    Seller,
    SellerDocument,
    State,
    UserProfile,
    UserRole,
    Warehouse,
    WarehouseServiceability,
    WarehouseStaffAssignment,
    WarehouseZone,
)


class FakeTokenVerifier:
    """Deterministic test verifier mapping bearer strings to verified AuthenticatedToken or 401."""

    def __init__(self, tokens: dict[str, AuthenticatedToken]) -> None:
        self.tokens = tokens

    def verify_token(self, token: str) -> AuthenticatedToken:
        if token == "expired-token":
            raise AppException(401, "AUTH_TOKEN_EXPIRED", "Authentication token has expired.")
        if token not in self.tokens:
            raise AppException(401, "AUTH_TOKEN_INVALID", "Invalid authentication token.")
        return self.tokens[token]


@pytest.fixture
def test_env() -> Generator[dict[str, object], None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # Create tables cleanly in SQLite (skip 'auth' schema table because SQLite has no 'auth' schema)
    tables_to_create = [t for t in Base.metadata.sorted_tables if t.schema != "auth"]
    # Remove schema-qualified FK checks cleanly for SQLite by binding via tables_to_create
    Base.metadata.create_all(bind=engine, tables=tables_to_create)

    SessionTesting = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)
    db = SessionTesting()

    # Seed Tamil Nadu geography & 2 central hubs
    tn = State(id=uuid.uuid4(), code="TN", name="Tamil Nadu", gst_state_code="33", is_launch_active=True)
    ka = State(id=uuid.uuid4(), code="KA", name="Karnataka", gst_state_code="29", is_launch_active=False)
    madurai = District(id=uuid.uuid4(), state_id=tn.id, name="Madurai", code="TN-MDU", is_active=True)
    chennai = District(id=uuid.uuid4(), state_id=tn.id, name="Chennai", code="TN-CHE", is_active=True)
    pin_mdu = Pincode(id=uuid.uuid4(), code="625001", district_id=madurai.id, locality_name="Madurai City Center", is_serviceable=True)
    pin_chn = Pincode(id=uuid.uuid4(), code="600001", district_id=chennai.id, locality_name="George Town, Chennai", is_serviceable=True)
    db.add_all([tn, ka, madurai, chennai, pin_mdu, pin_chn])
    db.flush()

    wh_mdu = Warehouse(
        id=uuid.uuid4(),
        code="TN-MDU-01",
        name="GramaKart Madurai Southern Hub (Demo)",
        address_line1="Kappalur Logistics Park",
        city="Madurai",
        pincode_id=pin_mdu.id,
        is_active=True,
    )
    wh_chn = Warehouse(
        id=uuid.uuid4(),
        code="TN-CHN-01",
        name="GramaKart Chennai Central Hub (Demo)",
        address_line1="SIDCO Ambattur",
        city="Chennai",
        pincode_id=pin_chn.id,
        is_active=True,
    )
    db.add_all([wh_mdu, wh_chn])
    db.flush()

    db.add_all([
        WarehouseZone(warehouse_id=wh_mdu.id, code="RCV-01", name="Receiving Dock", zone_type="receiving"),
        WarehouseZone(warehouse_id=wh_chn.id, code="STR-01", name="Storage", zone_type="storage"),
        WarehouseServiceability(
            warehouse_id=wh_mdu.id,
            district_id=madurai.id,
            priority=1,
            estimated_delivery_days=1,
            base_shipping_fee=Decimal("30.00"),
            is_active=True,
        ),
        WarehouseServiceability(
            warehouse_id=wh_chn.id,
            district_id=chennai.id,
            priority=1,
            estimated_delivery_days=1,
            base_shipping_fee=Decimal("30.00"),
            is_active=True,
        ),
    ])

    # Users across all 4 roles
    cust_a_id = uuid.uuid4()
    cust_b_id = uuid.uuid4()
    seller_a_id = uuid.uuid4()
    wh_staff_id = uuid.uuid4()
    admin_id = uuid.uuid4()
    unregistered_id = uuid.uuid4()

    db.add_all([
        UserProfile(id=cust_a_id, full_name="Customer A", email="custa@example.in", preferred_language="en"),
        UserProfile(id=cust_b_id, full_name="Customer B", email="custb@example.in", preferred_language="ta"),
        UserProfile(id=seller_a_id, full_name="Seller A", email="sellera@example.in", preferred_language="ta"),
        UserProfile(id=wh_staff_id, full_name="Staff Madurai", email="staff@example.in", preferred_language="en"),
        UserProfile(id=admin_id, full_name="Admin User", email="admin@example.in", preferred_language="en"),
    ])
    db.flush()

    db.add_all([
        UserRole(user_id=cust_a_id, role="customer"),
        UserRole(user_id=cust_b_id, role="customer"),
        UserRole(user_id=seller_a_id, role="customer"),
        UserRole(user_id=seller_a_id, role="seller"),
        UserRole(user_id=wh_staff_id, role="warehouse_staff"),
        UserRole(user_id=admin_id, role="admin"),
        WarehouseStaffAssignment(user_id=wh_staff_id, warehouse_id=wh_mdu.id, staff_role="operator"),
    ])

    seller_rec = Seller(
        id=uuid.uuid4(),
        user_id=seller_a_id,
        business_name="Cauvery Spice Collective",
        legal_name="Cauvery FPO Ltd",
        seller_type="fpo_cooperative",
        pan_number="ABCDE1234F",
        bank_account_holder="Cauvery FPO",
        bank_account_number_last4="1234",
        bank_account_number_encrypted="enc_placeholder",
        bank_ifsc_code="SBIN0001234",
        origin_address="Erode Main Road",
        origin_pincode_id=pin_mdu.id,
        onboarding_status="approved",
    )
    db.add(seller_rec)
    db.flush()
    db.add(
        SellerDocument(
            seller_id=seller_rec.id,
            document_type="pan_card",
            storage_path=f"{seller_rec.id}/pan.pdf",
            original_filename="pan.pdf",
            mime_type="application/pdf",
            file_size_bytes=1024,
            verification_status="verified",
        )
    )
    tn_id = tn.id
    pin_mdu_id = pin_mdu.id
    wh_mdu_id = wh_mdu.id
    wh_chn_id = wh_chn.id

    db.commit()
    db.close()

    tokens = {
        "tok-cust-a": AuthenticatedToken(user_id=cust_a_id, email="custa@example.in", claims={"user_metadata": {"role": "admin"}}),
        "tok-cust-b": AuthenticatedToken(user_id=cust_b_id, email="custb@example.in", claims={}),
        "tok-seller-a": AuthenticatedToken(user_id=seller_a_id, email="sellera@example.in", claims={}),
        "tok-wh-mdu": AuthenticatedToken(user_id=wh_staff_id, email="staff@example.in", claims={}),
        "tok-admin": AuthenticatedToken(user_id=admin_id, email="admin@example.in", claims={}),
        "tok-new-user": AuthenticatedToken(user_id=unregistered_id, email="newuser@example.in", claims={}),
    }

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        session = SessionTesting()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_jwt_verifier] = lambda: FakeTokenVerifier(tokens)

    with TestClient(app) as client:
        yield {
            "client": client,
            "tn_id": tn_id,
            "pin_mdu_id": pin_mdu_id,
            "wh_mdu_id": wh_mdu_id,
            "wh_chn_id": wh_chn_id,
        }


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_missing_invalid_and_expired_tokens_return_401(test_env: dict[str, object]) -> None:
    client: TestClient = test_env["client"]  # type: ignore[assignment]

    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers=_auth("bad-token")).status_code == 401

    exp_res = client.get("/api/v1/auth/me", headers=_auth("expired-token"))
    assert exp_res.status_code == 401
    assert exp_res.json()["error"]["code"] == "AUTH_TOKEN_EXPIRED"


def test_register_profile_assigns_customer_only_and_rejects_role_injection(test_env: dict[str, object]) -> None:
    client: TestClient = test_env["client"]  # type: ignore[assignment]

    # Attempting to inject "role": "admin" must be rejected with 422
    injected = client.post(
        "/api/v1/auth/register-profile",
        headers=_auth("tok-new-user"),
        json={"full_name": "Malicious User", "role": "admin"},
    )
    assert injected.status_code == 422

    # Legitimate registration always receives only ["customer"]
    created = client.post(
        "/api/v1/auth/register-profile",
        headers=_auth("tok-new-user"),
        json={"full_name": "Selvi Murugan", "preferred_language": "ta"},
    )
    assert created.status_code == 201
    assert created.json()["roles"] == ["customer"]

    # Calling /admin/warehouses must fail with 403
    assert client.get("/api/v1/admin/warehouses", headers=_auth("tok-new-user")).status_code == 403


def test_auth_me_ignores_token_role_claim_and_uses_db_roles(test_env: dict[str, object]) -> None:
    client: TestClient = test_env["client"]  # type: ignore[assignment]

    # Customer A's fake token metadata had role=admin, but DB holds only ["customer"]
    me_res = client.get("/api/v1/auth/me", headers=_auth("tok-cust-a"))
    assert me_res.status_code == 200
    assert me_res.json()["roles"] == ["customer"]


def test_customer_address_data_isolation(test_env: dict[str, object]) -> None:
    client: TestClient = test_env["client"]  # type: ignore[assignment]
    pin_mdu_id = str(test_env["pin_mdu_id"])

    create_res = client.post(
        "/api/v1/users/me/addresses",
        headers=_auth("tok-cust-a"),
        json={
            "label": "Home",
            "recipient_name": "Customer A",
            "recipient_phone": "+919876543210",
            "address_line1": "12 West Tower Street",
            "city_or_village": "Madurai",
            "pincode_id": pin_mdu_id,
            "is_default": True,
        },
    )
    assert create_res.status_code == 201
    addr_id = create_res.json()["id"]

    # Customer B cannot see, update, or delete Customer A's address
    assert client.get("/api/v1/users/me/addresses", headers=_auth("tok-cust-b")).json() == []
    assert (
        client.patch(
            f"/api/v1/users/me/addresses/{addr_id}",
            headers=_auth("tok-cust-b"),
            json={"label": "Hijacked"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/users/me/addresses/{addr_id}", headers=_auth("tok-cust-b")).status_code == 404


def test_seller_data_isolation(test_env: dict[str, object]) -> None:
    client: TestClient = test_env["client"]  # type: ignore[assignment]

    ok_res = client.get("/api/v1/seller/onboarding/status", headers=_auth("tok-seller-a"))
    assert ok_res.status_code == 200
    assert ok_res.json()["business_name"] == "Cauvery Spice Collective"
    assert len(ok_res.json()["documents"]) == 1

    # Customer A has no seller profile and cannot see Seller A's data
    other_res = client.get("/api/v1/seller/onboarding/status", headers=_auth("tok-cust-a"))
    assert other_res.status_code == 404


def test_warehouse_assignment_and_admin_rbac(test_env: dict[str, object]) -> None:
    client: TestClient = test_env["client"]  # type: ignore[assignment]
    wh_mdu_id = str(test_env["wh_mdu_id"])
    wh_chn_id = str(test_env["wh_chn_id"])

    # Customer blocked from warehouse & admin endpoints
    assert client.get("/api/v1/warehouse/my-warehouses", headers=_auth("tok-cust-a")).status_code == 403
    assert client.get("/api/v1/admin/warehouses", headers=_auth("tok-cust-a")).status_code == 403
    assert client.get("/api/v1/admin/warehouses", headers=_auth("tok-seller-a")).status_code == 403
    assert client.get("/api/v1/admin/warehouses", headers=_auth("tok-wh-mdu")).status_code == 403

    # Warehouse staff sees only Madurai hub and cannot read Chennai zones
    my_wh = client.get("/api/v1/warehouse/my-warehouses", headers=_auth("tok-wh-mdu"))
    assert my_wh.status_code == 200
    assert [w["code"] for w in my_wh.json()] == ["TN-MDU-01"]

    assert client.get(f"/api/v1/warehouse/{wh_mdu_id}/zones", headers=_auth("tok-wh-mdu")).status_code == 200
    denied = client.get(f"/api/v1/warehouse/{wh_chn_id}/zones", headers=_auth("tok-wh-mdu"))
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "WAREHOUSE_ACCESS_DENIED"

    # Admin sees all warehouses and can inspect any warehouse's zones
    admin_wh = client.get("/api/v1/admin/warehouses", headers=_auth("tok-admin"))
    assert admin_wh.status_code == 200
    assert {w["code"] for w in admin_wh.json()} == {"TN-MDU-01", "TN-CHN-01"}
    assert client.get(f"/api/v1/warehouse/{wh_chn_id}/zones", headers=_auth("tok-admin")).status_code == 200


def test_geography_endpoints_and_validation(test_env: dict[str, object]) -> None:
    client: TestClient = test_env["client"]  # type: ignore[assignment]
    tn_id = str(test_env["tn_id"])

    all_states = client.get("/api/v1/geography/states")
    assert all_states.status_code == 200
    assert all_states.json()["total"] == 2

    launch_states = client.get("/api/v1/geography/states?launch_active_only=true")
    assert launch_states.status_code == 200
    assert [s["code"] for s in launch_states.json()["items"]] == ["TN"]

    districts = client.get(f"/api/v1/geography/districts?state_id={tn_id}")
    assert districts.status_code == 200
    assert {d["name"] for d in districts.json()["items"]} == {"Madurai", "Chennai"}

    pin_ok = client.get("/api/v1/geography/pincodes/625001")
    assert pin_ok.status_code == 200
    assert pin_ok.json()["primary_warehouse"]["warehouse_code"] == "TN-MDU-01"

    assert client.get("/api/v1/geography/pincodes/012345").status_code == 422
    assert client.get("/api/v1/geography/pincodes/699999").status_code == 404


def test_seed_sql_every_insert_uses_on_conflict_idempotency() -> None:
    from pathlib import Path
    import re

    seed_path = Path(__file__).resolve().parents[2] / "supabase" / "seed" / "001_tamil_nadu_launch.sql"
    sql = seed_path.read_text(encoding="utf-8")
    statements = [s.strip() for s in sql.split(";") if "INSERT INTO" in s.upper()]
    assert len(statements) == 7
    for stmt in statements:
        assert re.search(r"ON CONFLICT\s+.*DO\s+(NOTHING|UPDATE)", stmt, flags=re.IGNORECASE | re.DOTALL)

