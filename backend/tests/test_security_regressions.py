"""Security regression tests for isolation, privilege escalation, and suspended accounts."""

from __future__ import annotations

import uuid
from collections.abc import Generator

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
    UserAddress,
    UserProfile,
    UserRole,
    Warehouse,
    WarehouseStaffAssignment,
    WarehouseZone,
)


class RegressionTokenVerifier:
    """Maps test bearer strings to deterministic verified tokens."""

    def __init__(self, tokens: dict[str, AuthenticatedToken]) -> None:
        self.tokens = tokens

    def verify_token(self, token: str) -> AuthenticatedToken:
        if token not in self.tokens:
            raise AppException(401, "AUTH_TOKEN_INVALID", "Invalid authentication token.")
        return self.tokens[token]


@pytest.fixture
def security_env() -> Generator[dict[str, object], None, None]:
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
    chn = District(id=uuid.uuid4(), state_id=tn.id, name="Chennai", code="TN-CHE", is_active=True)
    pin_mdu = Pincode(id=uuid.uuid4(), code="625001", district_id=mdu.id, locality_name="Madurai City", is_serviceable=True)
    pin_chn = Pincode(id=uuid.uuid4(), code="600001", district_id=chn.id, locality_name="Chennai Central", is_serviceable=True)
    db.add_all([tn, mdu, chn, pin_mdu, pin_chn])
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
    wh_chn = Warehouse(
        id=uuid.uuid4(),
        code="TN-CHN-01",
        name="Chennai Hub",
        address_line1="Ambattur",
        city="Chennai",
        pincode_id=pin_chn.id,
        is_active=True,
    )
    db.add_all([wh_mdu, wh_chn])
    db.flush()
    db.add_all([
        WarehouseZone(warehouse_id=wh_mdu.id, code="RCV-01", name="Receiving", zone_type="receiving"),
        WarehouseZone(warehouse_id=wh_chn.id, code="RCV-01", name="Receiving", zone_type="receiving"),
    ])

    cust_a_id = uuid.uuid4()
    cust_b_id = uuid.uuid4()
    seller_a_user_id = uuid.uuid4()
    seller_b_user_id = uuid.uuid4()
    staff_id = uuid.uuid4()
    revoked_staff_id = uuid.uuid4()
    suspended_id = uuid.uuid4()
    admin_id = uuid.uuid4()

    db.add_all([
        UserProfile(id=cust_a_id, full_name="Customer A", email="ca@example.in", preferred_language="en", is_active=True),
        UserProfile(id=cust_b_id, full_name="Customer B", email="cb@example.in", preferred_language="ta", is_active=True),
        UserProfile(id=seller_a_user_id, full_name="Seller A", email="sa@example.in", preferred_language="ta", is_active=True),
        UserProfile(id=seller_b_user_id, full_name="Seller B", email="sb@example.in", preferred_language="en", is_active=True),
        UserProfile(id=staff_id, full_name="Staff MDU", email="staff@example.in", preferred_language="en", is_active=True),
        UserProfile(id=revoked_staff_id, full_name="Revoked Staff", email="revoked@example.in", preferred_language="en", is_active=True),
        UserProfile(id=suspended_id, full_name="Suspended User", email="susp@example.in", preferred_language="en", is_active=False),
        UserProfile(id=admin_id, full_name="Admin", email="admin@example.in", preferred_language="en", is_active=True),
    ])
    db.flush()

    db.add_all([
        UserRole(user_id=cust_a_id, role="customer"),
        UserRole(user_id=cust_b_id, role="customer"),
        UserRole(user_id=seller_a_user_id, role="customer"),
        UserRole(user_id=seller_a_user_id, role="seller"),
        UserRole(user_id=seller_b_user_id, role="customer"),
        UserRole(user_id=seller_b_user_id, role="seller"),
        UserRole(user_id=staff_id, role="warehouse_staff"),
        # Active profile + active assignment, but warehouse_staff role was deactivated/revoked
        UserRole(user_id=revoked_staff_id, role="customer", is_active=True),
        UserRole(user_id=revoked_staff_id, role="warehouse_staff", is_active=False),
        # Suspended account even holds elevated roles, which must still be blocked
        UserRole(user_id=suspended_id, role="customer"),
        UserRole(user_id=suspended_id, role="seller"),
        UserRole(user_id=suspended_id, role="warehouse_staff"),
        UserRole(user_id=admin_id, role="admin"),
        WarehouseStaffAssignment(user_id=staff_id, warehouse_id=wh_mdu.id, staff_role="operator", is_active=True),
        WarehouseStaffAssignment(user_id=revoked_staff_id, warehouse_id=wh_mdu.id, staff_role="operator", is_active=True),
        WarehouseStaffAssignment(user_id=suspended_id, warehouse_id=wh_mdu.id, staff_role="operator"),
    ])

    addr_a = UserAddress(
        id=uuid.uuid4(),
        user_id=cust_a_id,
        label="Home",
        recipient_name="Customer A",
        recipient_phone="+919876500001",
        address_line1="10 Anna Salai",
        city_or_village="Madurai",
        pincode_id=pin_mdu.id,
        is_default=True,
    )
    db.add(addr_a)

    seller_a = Seller(
        id=uuid.uuid4(),
        user_id=seller_a_user_id,
        business_name="Erode Turmeric FPO",
        legal_name="Erode FPO Ltd",
        seller_type="fpo_cooperative",
        pan_number="ABCDE1234F",
        bank_account_holder="Erode FPO",
        bank_account_number_last4="1111",
        bank_account_number_encrypted="enc_a",
        bank_ifsc_code="SBIN0001111",
        origin_address="Erode",
        origin_pincode_id=pin_mdu.id,
        onboarding_status="approved",
    )
    seller_b = Seller(
        id=uuid.uuid4(),
        user_id=seller_b_user_id,
        business_name="Kanchi Silk Collective",
        legal_name="Kanchi Weavers Ltd",
        seller_type="shg_collective",
        pan_number="FGHIJ5678K",
        bank_account_holder="Kanchi SHG",
        bank_account_number_last4="2222",
        bank_account_number_encrypted="enc_b",
        bank_ifsc_code="SBIN0002222",
        origin_address="Kanchipuram",
        origin_pincode_id=pin_chn.id,
        onboarding_status="approved",
    )
    db.add_all([seller_a, seller_b])
    db.flush()

    db.add_all([
        SellerDocument(
            seller_id=seller_a.id,
            document_type="pan_card",
            storage_path=f"{seller_a.id}/pan.pdf",
            original_filename="seller_a_pan.pdf",
            mime_type="application/pdf",
            file_size_bytes=512,
            verification_status="verified",
        ),
        SellerDocument(
            seller_id=seller_b.id,
            document_type="pan_card",
            storage_path=f"{seller_b.id}/pan.pdf",
            original_filename="seller_b_pan.pdf",
            mime_type="application/pdf",
            file_size_bytes=512,
            verification_status="verified",
        ),
    ])

    addr_a_id = addr_a.id
    wh_mdu_id = wh_mdu.id
    wh_chn_id = wh_chn.id
    db.commit()
    db.close()

    tokens = {
        "cust_a": AuthenticatedToken(user_id=cust_a_id, email="ca@example.in", claims={"app_metadata": {"role": "admin"}}),
        "cust_b": AuthenticatedToken(user_id=cust_b_id, email="cb@example.in", claims={}),
        "seller_a": AuthenticatedToken(user_id=seller_a_user_id, email="sa@example.in", claims={}),
        "seller_b": AuthenticatedToken(user_id=seller_b_user_id, email="sb@example.in", claims={}),
        "staff": AuthenticatedToken(user_id=staff_id, email="staff@example.in", claims={}),
        "revoked_staff": AuthenticatedToken(user_id=revoked_staff_id, email="revoked@example.in", claims={}),
        "suspended": AuthenticatedToken(user_id=suspended_id, email="susp@example.in", claims={}),
        "admin": AuthenticatedToken(user_id=admin_id, email="admin@example.in", claims={}),
    }

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        session = SessionTesting()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_jwt_verifier] = lambda: RegressionTokenVerifier(tokens)

    with TestClient(app) as client:
        yield {
            "client": client,
            "SessionTesting": SessionTesting,
            "cust_a_id": cust_a_id,
            "addr_a_id": addr_a_id,
            "wh_mdu_id": wh_mdu_id,
            "wh_chn_id": wh_chn_id,
        }


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def test_customer_cannot_access_other_customer_profile_or_address(security_env: dict[str, object]) -> None:
    client: TestClient = security_env["client"]  # type: ignore[assignment]
    addr_a_id = security_env["addr_a_id"]

    # /users/me and /auth/me bind strictly to token.user_id, never Customer A's ID
    me_b = client.get("/api/v1/auth/me", headers=_hdr("cust_b"))
    assert me_b.status_code == 200
    assert me_b.json()["email"] == "cb@example.in"

    assert client.get("/api/v1/users/me/addresses", headers=_hdr("cust_b")).json() == []
    assert (
        client.patch(
            f"/api/v1/users/me/addresses/{addr_a_id}",
            headers=_hdr("cust_b"),
            json={"label": "Tampered"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/users/me/addresses/{addr_a_id}", headers=_hdr("cust_b")).status_code == 404


def test_customer_cannot_change_is_active_or_email_via_profile_update(security_env: dict[str, object]) -> None:
    client: TestClient = security_env["client"]  # type: ignore[assignment]
    SessionTesting = security_env["SessionTesting"]
    cust_a_id = security_env["cust_a_id"]

    res_active = client.patch(
        "/api/v1/users/me",
        headers=_hdr("cust_a"),
        json={"is_active": False},
    )
    assert res_active.status_code == 422

    res_email = client.patch(
        "/api/v1/users/me",
        headers=_hdr("cust_a"),
        json={"email": "hijack@example.in"},
    )
    assert res_email.status_code == 422

    # Valid update succeeds and preserves is_active=True & original email
    ok = client.patch("/api/v1/users/me", headers=_hdr("cust_a"), json={"preferred_language": "ta"})
    assert ok.status_code == 200
    assert ok.json()["is_active"] is True
    assert ok.json()["email"] == "ca@example.in"

    with SessionTesting() as db:  # type: ignore[operator]
        prof = db.get(UserProfile, cust_a_id)
        assert prof is not None and prof.is_active is True and prof.email == "ca@example.in"


def test_customer_cannot_promote_themselves_to_admin(security_env: dict[str, object]) -> None:
    client: TestClient = security_env["client"]  # type: ignore[assignment]

    # Even with app_metadata.role=admin in token, DB role remains customer only
    me = client.get("/api/v1/auth/me", headers=_hdr("cust_a"))
    assert me.status_code == 200
    assert me.json()["roles"] == ["customer"]

    # Attempting role injection on profile update or admin endpoint fails
    assert client.patch("/api/v1/users/me", headers=_hdr("cust_a"), json={"roles": ["admin"]}).status_code == 422
    assert client.get("/api/v1/admin/warehouses", headers=_hdr("cust_a")).status_code == 403


def test_seller_cannot_access_another_sellers_records(security_env: dict[str, object]) -> None:
    client: TestClient = security_env["client"]  # type: ignore[assignment]

    res_a = client.get("/api/v1/seller/onboarding/status", headers=_hdr("seller_a"))
    res_b = client.get("/api/v1/seller/onboarding/status", headers=_hdr("seller_b"))
    assert res_a.status_code == 200
    assert res_b.status_code == 200
    assert res_a.json()["business_name"] == "Erode Turmeric FPO"
    assert [d["original_filename"] for d in res_a.json()["documents"]] == ["seller_a_pan.pdf"]
    assert res_b.json()["business_name"] == "Kanchi Silk Collective"
    assert [d["original_filename"] for d in res_b.json()["documents"]] == ["seller_b_pan.pdf"]

    # Approved sellers are denied direct warehouse staff/admin directory endpoints
    assert client.get("/api/v1/warehouse/my-warehouses", headers=_hdr("seller_a")).status_code == 403
    assert client.get("/api/v1/admin/warehouses", headers=_hdr("seller_a")).status_code == 403


def test_warehouse_staff_cannot_access_unassigned_warehouse(security_env: dict[str, object]) -> None:
    client: TestClient = security_env["client"]  # type: ignore[assignment]
    wh_mdu_id = security_env["wh_mdu_id"]
    wh_chn_id = security_env["wh_chn_id"]

    assert client.get(f"/api/v1/warehouse/{wh_mdu_id}/zones", headers=_hdr("staff")).status_code == 200
    res = client.get(f"/api/v1/warehouse/{wh_chn_id}/zones", headers=_hdr("staff"))
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "WAREHOUSE_ACCESS_DENIED"


def test_revoked_warehouse_staff_role_with_active_assignment_is_denied(security_env: dict[str, object]) -> None:
    client: TestClient = security_env["client"]  # type: ignore[assignment]
    wh_mdu_id = security_env["wh_mdu_id"]

    res_list = client.get("/api/v1/warehouse/my-warehouses", headers=_hdr("revoked_staff"))
    assert res_list.status_code == 403
    assert res_list.json()["error"]["code"] == "FORBIDDEN_ROLE"

    res_zones = client.get(f"/api/v1/warehouse/{wh_mdu_id}/zones", headers=_hdr("revoked_staff"))
    assert res_zones.status_code == 403
    assert res_zones.json()["error"]["code"] == "FORBIDDEN_ROLE"


def test_suspended_account_blocked_on_all_protected_endpoints(security_env: dict[str, object]) -> None:
    client: TestClient = security_env["client"]  # type: ignore[assignment]
    wh_mdu_id = security_env["wh_mdu_id"]

    for method, path in [
        ("GET", "/api/v1/auth/me"),
        ("PATCH", "/api/v1/users/me"),
        ("GET", "/api/v1/users/me/addresses"),
        ("GET", "/api/v1/seller/onboarding/status"),
        ("GET", "/api/v1/warehouse/my-warehouses"),
        ("GET", f"/api/v1/warehouse/{wh_mdu_id}/zones"),
    ]:
        kwargs = {"json": {"full_name": "Bypass"}} if method == "PATCH" else {}
        res = client.request(method, path, headers=_hdr("suspended"), **kwargs)
        assert res.status_code == 403, f"Expected 403 for {method} {path}, got {res.status_code}"
        assert res.json()["error"]["code"] == "ACCOUNT_DISABLED"


def test_admin_access_remains_functional(security_env: dict[str, object]) -> None:
    client: TestClient = security_env["client"]  # type: ignore[assignment]
    wh_chn_id = security_env["wh_chn_id"]

    assert client.get("/api/v1/admin/warehouses", headers=_hdr("admin")).status_code == 200
    assert client.get("/api/v1/warehouse/my-warehouses", headers=_hdr("admin")).status_code == 200
    assert client.get(f"/api/v1/warehouse/{wh_chn_id}/zones", headers=_hdr("admin")).status_code == 200
