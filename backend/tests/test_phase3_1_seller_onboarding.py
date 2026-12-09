"""Phase 3.1 tests for seller KYC onboarding, private docs, admin approval, and Phase 3 listing integration."""

from __future__ import annotations

import uuid
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from cryptography.fernet import Fernet

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.security import AuthenticatedToken, get_jwt_verifier
from app.core.storage import (
    StoredObjectMetadata,
    decrypt_bank_account_number,
    encrypt_bank_account_number,
    get_storage_client,
)
from app.main import create_app
from app.models import Base, Category, District, Pincode, Seller, SellerDocument, State, UserProfile, UserRole


class OnboardingTokenVerifier:
    def __init__(self, tokens: dict[str, AuthenticatedToken]) -> None:
        self.tokens = tokens

    def verify_token(self, token: str) -> AuthenticatedToken:
        if token not in self.tokens:
            raise AppException(401, "AUTH_TOKEN_INVALID", "Invalid token.")
        return self.tokens[token]


class MockStorageClient:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], StoredObjectMetadata] = {}
        self.auto_stage_uploads: bool = True

    def create_signed_upload_url(self, bucket: str, path: str, expires_in: int = 120) -> str:
        if self.auto_stage_uploads:
            lower = path.lower()
            if lower.endswith(".png"):
                mime = "image/png"
            elif lower.endswith(".webp"):
                mime = "image/webp"
            elif lower.endswith((".jpg", ".jpeg")):
                mime = "image/jpeg"
            else:
                mime = "application/pdf"
            self.objects[(bucket, path)] = StoredObjectMetadata(content_type=mime, size_bytes=2048)
        return f"https://signed-storage.example.test/upload/{bucket}/{path}?exp={expires_in}"

    def create_signed_download_url(self, bucket: str, path: str, expires_in: int = 60) -> str:
        return f"https://signed-storage.example.test/read/{bucket}/{path}?exp={expires_in}"

    def get_object_metadata(self, bucket: str, path: str) -> StoredObjectMetadata:
        meta = self.objects.get((bucket, path))
        if meta is None:
            raise AppException(
                status_code=400,
                code="DOCUMENT_NOT_UPLOADED",
                message="Document has not been uploaded to storage yet.",
            )
        return meta


@pytest.fixture
def configured_fernet_key(monkeypatch: pytest.MonkeyPatch) -> Generator[str, None, None]:
    key = Fernet.generate_key().decode("ascii")
    monkeypatch.setenv("FIELD_ENCRYPTION_KEY", key)
    get_settings.cache_clear()
    try:
        yield key
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


@pytest.fixture
def onboarding_env(configured_fernet_key: str) -> Generator[dict[str, object], None, None]:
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
    erd = District(id=uuid.uuid4(), state_id=tn.id, name="Erode", code="TN-ERD", is_active=True)
    db.add_all([tn, erd])
    db.flush()

    pin_erd = Pincode(id=uuid.uuid4(), code="638001", district_id=erd.id, locality_name="Erode Fort", is_serviceable=True)
    cat_spice = Category(
        id=uuid.uuid4(),
        name="Spices",
        slug="spices",
        default_gst_rate="5.00",
        default_commission_rate="8.00",
        is_active=True,
    )
    db.add_all([pin_erd, cat_spice])

    applicant_a_id = uuid.uuid4()
    applicant_b_id = uuid.uuid4()
    customer_id = uuid.uuid4()
    admin_id = uuid.uuid4()

    db.add_all([
        UserProfile(id=applicant_a_id, full_name="Kavitha Seller", email="kavitha@example.in", preferred_language="ta", is_active=True),
        UserProfile(id=applicant_b_id, full_name="Ravi Seller", email="ravi@example.in", preferred_language="en", is_active=True),
        UserProfile(id=customer_id, full_name="Plain Buyer", email="buyer@example.in", preferred_language="en", is_active=True),
        UserProfile(id=admin_id, full_name="GramaKart Admin", email="admin@example.in", preferred_language="en", is_active=True),
    ])
    db.flush()

    db.add_all([
        UserRole(user_id=applicant_a_id, role="customer", is_active=True),
        UserRole(user_id=applicant_b_id, role="customer", is_active=True),
        UserRole(user_id=customer_id, role="customer", is_active=True),
        UserRole(user_id=admin_id, role="admin", is_active=True),
    ])
    db.commit()
    ids = {
        "pin_erd_id": str(pin_erd.id),
        "cat_spice_id": str(cat_spice.id),
        "applicant_a_id": applicant_a_id,
    }
    db.close()

    tokens = {
        "seller_a": AuthenticatedToken(user_id=applicant_a_id, email="kavitha@example.in", claims={}),
        "seller_b": AuthenticatedToken(user_id=applicant_b_id, email="ravi@example.in", claims={}),
        "buyer": AuthenticatedToken(user_id=customer_id, email="buyer@example.in", claims={}),
        "admin": AuthenticatedToken(user_id=admin_id, email="admin@example.in", claims={}),
    }

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        session = SessionTesting()
        try:
            yield session
        finally:
            session.close()

    mock_storage = MockStorageClient()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_jwt_verifier] = lambda: OnboardingTokenVerifier(tokens)
    app.dependency_overrides[get_storage_client] = lambda: mock_storage

    with TestClient(app) as client:
        yield {
            "client": client,
            "SessionTesting": SessionTesting,
            "storage": mock_storage,
            "encryption_key": configured_fernet_key,
            **ids,
        }


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def test_full_seller_onboarding_admin_approval_and_listing_access(
    onboarding_env: dict[str, object],
) -> None:
    client: TestClient = onboarding_env["client"]  # type: ignore[assignment]
    SessionTesting = onboarding_env["SessionTesting"]
    pin_erd_id = str(onboarding_env["pin_erd_id"])
    cat_spice_id = str(onboarding_env["cat_spice_id"])
    applicant_a_id = onboarding_env["applicant_a_id"]

    # Unauthenticated request rejected
    assert client.get("/api/v1/seller/onboarding/status").status_code == 401

    # Before onboarding profile exists
    assert client.get("/api/v1/seller/onboarding/status", headers=_hdr("seller_a")).status_code == 404

    # Attempting self-approval field injection fails validation (422)
    injected = client.post(
        "/api/v1/seller/onboarding",
        headers=_hdr("seller_a"),
        json={
            "business_name": "Erode Spice Co",
            "legal_name": "Erode Spice FPO",
            "seller_type": "fpo_cooperative",
            "pan_number": "ABCDE1234F",
            "bank_account_holder": "Erode Spice FPO",
            "bank_account_number": "123456789012",
            "bank_ifsc_code": "SBIN0001234",
            "origin_address": "14 Turmeric Market",
            "origin_pincode_id": pin_erd_id,
            "onboarding_status": "approved",
        },
    )
    assert injected.status_code == 422

    # Unapproved applicant cannot use operational seller catalog or listing endpoints
    assert client.get("/api/v1/seller/listings", headers=_hdr("seller_a")).status_code == 403
    assert client.get("/api/v1/seller/catalog/search", headers=_hdr("seller_a")).status_code == 403

    # Create draft onboarding profile with GSTIN
    draft = client.post(
        "/api/v1/seller/onboarding",
        headers=_hdr("seller_a"),
        json={
            "business_name": "Erode Spice Co",
            "legal_name": "Erode Spice FPO",
            "seller_type": "fpo_cooperative",
            "gstin": "33ABCDE1234F1Z5",
            "pan_number": "abcde1234f",
            "bank_account_holder": "Erode Spice FPO",
            "bank_account_number": "987654321098",
            "bank_ifsc_code": "sbin0001234",
            "origin_address": "14 Turmeric Market, Erode",
            "origin_pincode_id": pin_erd_id,
        },
    )
    assert draft.status_code == 200
    d_json = draft.json()
    seller_a_id = d_json["id"]
    assert d_json["onboarding_status"] == "draft"
    assert d_json["pan_number"] == "ABCDE1234F"
    assert d_json["bank_account_number_last4"] == "1098"
    assert "bank_account_number_encrypted" not in d_json

    # Bank account number stored encrypted in PostgreSQL (never plaintext)
    with SessionTesting() as db:  # type: ignore[operator]
        s_row = db.get(Seller, uuid.UUID(seller_a_id))
        assert s_row is not None and s_row.bank_account_number_encrypted != "987654321098"

    # Submitting without required KYC documents fails with 422
    submit_missing = client.post("/api/v1/seller/onboarding/submit", headers=_hdr("seller_a"))
    assert submit_missing.status_code == 422
    assert submit_missing.json()["error"]["code"] == "MISSING_REQUIRED_DOCUMENTS"

    # Applicant B creates their own draft to verify cross-seller isolation
    draft_b = client.post(
        "/api/v1/seller/onboarding",
        headers=_hdr("seller_b"),
        json={
            "business_name": "Kongu Honey SHG",
            "legal_name": "Kongu Honey",
            "seller_type": "shg_collective",
            "pan_number": "FGHIJ5678K",
            "bank_account_holder": "Kongu Honey",
            "bank_account_number": "111122223333",
            "bank_ifsc_code": "SBIN0005678",
            "origin_address": "22 Forest Rd",
            "origin_pincode_id": pin_erd_id,
        },
    )
    assert draft_b.status_code == 200
    seller_b_id = draft_b.json()["id"]

    # Seller A cannot register a document inside Seller B's folder
    cross_path = client.post(
        "/api/v1/seller/documents",
        headers=_hdr("seller_a"),
        json={
            "document_type": "pan_card",
            "storage_path": f"{seller_b_id}/hijack.pdf",
            "original_filename": "hijack.pdf",
            "mime_type": "application/pdf",
            "file_size_bytes": 1024,
        },
    )
    assert cross_path.status_code == 422

    # Register required documents (PAN, Cancelled Cheque, GST Certificate) via signed upload flow
    doc_ids: list[str] = []
    for doc_type, fname in [
        ("pan_card", "pan.pdf"),
        ("bank_cancelled_cheque", "cheque.png"),
        ("gst_certificate", "gst.pdf"),
    ]:
        mime = "image/png" if fname.endswith(".png") else "application/pdf"
        up_res = client.post(
            "/api/v1/seller/documents/upload-url",
            headers=_hdr("seller_a"),
            json={"document_type": doc_type, "filename": fname, "mime_type": mime, "file_size_bytes": 2048},
        )
        assert up_res.status_code == 200
        storage_path = up_res.json()["storage_path"]
        assert storage_path.startswith(f"{seller_a_id}/")

        reg_res = client.post(
            "/api/v1/seller/documents",
            headers=_hdr("seller_a"),
            json={
                "document_type": doc_type,
                "storage_path": storage_path,
                "original_filename": fname,
                "mime_type": mime,
                "file_size_bytes": 2048,
            },
        )
        assert reg_res.status_code == 201
        doc_ids.append(reg_res.json()["id"])

    # Ownership isolation on private signed document URLs
    assert client.get(f"/api/v1/seller/documents/{doc_ids[0]}/download-url", headers=_hdr("seller_a")).status_code == 200
    assert client.get(f"/api/v1/seller/documents/{doc_ids[0]}/download-url", headers=_hdr("seller_b")).status_code == 403
    assert client.get(f"/api/v1/seller/documents/{doc_ids[0]}/download-url", headers=_hdr("buyer")).status_code == 403
    assert client.get(f"/api/v1/seller/documents/{doc_ids[0]}/download-url", headers=_hdr("admin")).status_code == 200

    # Seller A views own status & submits onboarding
    sub = client.post("/api/v1/seller/onboarding/submit", headers=_hdr("seller_a"))
    assert sub.status_code == 200 and sub.json()["onboarding_status"] == "submitted"
    assert client.get("/api/v1/seller/onboarding/status", headers=_hdr("seller_a")).json()["onboarding_status"] == "submitted"

    # Non-admin users cannot access admin seller queue or approve sellers
    assert client.get("/api/v1/admin/sellers", headers=_hdr("seller_a")).status_code == 403
    assert client.get("/api/v1/admin/sellers", headers=_hdr("buyer")).status_code == 403
    assert (
        client.post(
            f"/api/v1/admin/sellers/{seller_a_id}/decision",
            headers=_hdr("seller_a"),
            json={"decision": "approved"},
        ).status_code
        == 403
    )

    # Admin inspects queue & details
    queue = client.get("/api/v1/admin/sellers?onboarding_status=submitted", headers=_hdr("admin"))
    assert queue.status_code == 200 and [s["id"] for s in queue.json()] == [seller_a_id]
    detail = client.get(f"/api/v1/admin/sellers/{seller_a_id}", headers=_hdr("admin"))
    assert detail.status_code == 200 and detail.json()["applicant_email"] == "kavitha@example.in"

    # Admin rejects application cleanly (reason required)
    assert (
        client.post(
            f"/api/v1/admin/sellers/{seller_a_id}/decision",
            headers=_hdr("admin"),
            json={"decision": "rejected"},
        ).status_code
        == 422
    )
    rejected = client.post(
        f"/api/v1/admin/sellers/{seller_a_id}/decision",
        headers=_hdr("admin"),
        json={"decision": "rejected", "reason": "Address needs landmark"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["onboarding_status"] == "rejected"
    assert rejected.json()["rejection_reason"] == "Address needs landmark"

    # Still blocked from operational listings while rejected
    assert client.get("/api/v1/seller/listings", headers=_hdr("seller_a")).status_code == 403

    # Seller updates info (moves rejected -> draft) and resubmits
    updated = client.post(
        "/api/v1/seller/onboarding",
        headers=_hdr("seller_a"),
        json={
            "business_name": "Erode Spice Co",
            "legal_name": "Erode Spice FPO",
            "seller_type": "fpo_cooperative",
            "gstin": "33ABCDE1234F1Z5",
            "pan_number": "ABCDE1234F",
            "bank_account_holder": "Erode Spice FPO",
            "bank_ifsc_code": "SBIN0001234",
            "origin_address": "14 Turmeric Market, Near Clock Tower, Erode",
            "origin_pincode_id": pin_erd_id,
        },
    )
    assert updated.status_code == 200 and updated.json()["onboarding_status"] == "draft"
    assert client.post("/api/v1/seller/onboarding/submit", headers=_hdr("seller_a")).status_code == 200

    # Admin verifies a document and approves Seller A (twice to verify no duplicate user_roles)
    assert (
        client.patch(
            f"/api/v1/admin/sellers/{seller_a_id}/documents/{doc_ids[0]}",
            headers=_hdr("admin"),
            json={"verification_status": "verified"},
        ).status_code
        == 200
    )
    approved = client.post(
        f"/api/v1/admin/sellers/{seller_a_id}/decision",
        headers=_hdr("admin"),
        json={"decision": "approved", "reason": "All KYC docs verified"},
    )
    assert approved.status_code == 200 and approved.json()["onboarding_status"] == "approved"
    # Repeated approval stays idempotent on user_roles
    assert (
        client.post(
            f"/api/v1/admin/sellers/{seller_a_id}/decision",
            headers=_hdr("admin"),
            json={"decision": "approved"},
        ).status_code
        == 200
    )

    with SessionTesting() as db:  # type: ignore[operator]
        role_rows = db.scalars(
            select(UserRole).where(UserRole.user_id == applicant_a_id, UserRole.role == "seller")
        ).all()
        assert len(role_rows) == 1 and role_rows[0].is_active is True

    # /auth/me reflects active seller role immediately
    me = client.get("/api/v1/auth/me", headers=_hdr("seller_a"))
    assert me.status_code == 200 and "seller" in me.json()["roles"]

    # Approved Seller A can now propose products & access /api/v1/seller/listings
    assert client.get("/api/v1/seller/listings", headers=_hdr("seller_a")).status_code == 200
    prop = client.post(
        "/api/v1/seller/catalog/proposals",
        headers=_hdr("seller_a"),
        json={
            "category_id": cat_spice_id,
            "title": "Erode Organic Turmeric",
            "description": "Authentic GI-tagged Erode turmeric powder.",
            "hsn_code": "09103030",
            "gst_rate": "5.00",
            "variants": [
                {
                    "sku_code": "TURM-ERD-100",
                    "variant_label": "100g",
                    "unit_of_measure": "g",
                    "net_quantity": 100,
                    "gross_weight_grams": 120,
                }
            ],
        },
    )
    assert prop.status_code == 201

    # Suspending seller revokes active seller role cleanly and locks operational access
    susp = client.post(
        f"/api/v1/admin/sellers/{seller_a_id}/decision",
        headers=_hdr("admin"),
        json={"decision": "suspended", "reason": "Audit hold"},
    )
    assert susp.status_code == 200 and susp.json()["onboarding_status"] == "suspended"
    assert client.get("/api/v1/seller/listings", headers=_hdr("seller_a")).status_code == 403

    # API responses never leak full bank account numbers
    status_resp = client.get("/api/v1/seller/onboarding/status", headers=_hdr("seller_a"))
    assert status_resp.status_code == 200
    assert "987654321098" not in status_resp.text
    assert "bank_account_number_encrypted" not in status_resp.text
    admin_detail_resp = client.get(f"/api/v1/admin/sellers/{seller_a_id}", headers=_hdr("admin"))
    assert admin_detail_resp.status_code == 200
    assert "987654321098" not in admin_detail_resp.text
    assert "bank_account_number_encrypted" not in admin_detail_resp.text

    # Document registration must verify actual object presence, MIME type, and size in storage
    mock_storage: MockStorageClient = client.app.dependency_overrides[get_storage_client]()  # type: ignore[assignment]
    mock_storage.auto_stage_uploads = False
    un_up = client.post(
        "/api/v1/seller/documents/upload-url",
        headers=_hdr("seller_b"),
        json={"document_type": "pan_card", "filename": "missing.pdf", "mime_type": "application/pdf", "file_size_bytes": 2048},
    )
    assert un_up.status_code == 200
    missing_path = un_up.json()["storage_path"]
    res_missing = client.post(
        "/api/v1/seller/documents",
        headers=_hdr("seller_b"),
        json={
            "document_type": "pan_card",
            "storage_path": missing_path,
            "original_filename": "missing.pdf",
            "mime_type": "application/pdf",
            "file_size_bytes": 2048,
        },
    )
    assert res_missing.status_code == 400 and res_missing.json()["error"]["code"] == "DOCUMENT_NOT_UPLOADED"

    # Malicious object uploaded to signed URL with disallowed MIME type is rejected on registration
    mock_storage.objects[("seller-documents", missing_path)] = StoredObjectMetadata(
        content_type="application/x-msdownload", size_bytes=2048
    )
    res_bad_mime = client.post(
        "/api/v1/seller/documents",
        headers=_hdr("seller_b"),
        json={
            "document_type": "pan_card",
            "storage_path": missing_path,
            "original_filename": "missing.pdf",
            "mime_type": "application/pdf",
            "file_size_bytes": 2048,
        },
    )
    assert res_bad_mime.status_code == 422 and res_bad_mime.json()["error"]["code"] == "INVALID_FILE_TYPE"

    # Oversized object (> 10MB) uploaded to signed URL is rejected even if client claims 2048 bytes
    mock_storage.objects[("seller-documents", missing_path)] = StoredObjectMetadata(
        content_type="application/pdf", size_bytes=11 * 1024 * 1024
    )
    res_oversized = client.post(
        "/api/v1/seller/documents",
        headers=_hdr("seller_b"),
        json={
            "document_type": "pan_card",
            "storage_path": missing_path,
            "original_filename": "missing.pdf",
            "mime_type": "application/pdf",
            "file_size_bytes": 2048,
        },
    )
    assert res_oversized.status_code == 422 and res_oversized.json()["error"]["code"] == "INVALID_FILE_SIZE"

    with SessionTesting() as db:  # type: ignore[operator]
        persisted_bad = db.scalars(
            select(SellerDocument).where(SellerDocument.storage_path == missing_path)
        ).all()
        assert persisted_bad == []


def test_bank_account_encryption_fail_closed_and_restart_roundtrip(monkeypatch: pytest.MonkeyPatch) -> None:
    plaintext_account = "987654321098"
    try:
        # Missing FIELD_ENCRYPTION_KEY fails closed without generating an ephemeral key
        monkeypatch.delenv("FIELD_ENCRYPTION_KEY", raising=False)
        get_settings.cache_clear()
        with pytest.raises(AppException) as missing_exc:
            encrypt_bank_account_number(plaintext_account, settings=get_settings().model_copy(update={"field_encryption_key": None}))
        assert missing_exc.value.status_code == 500
        assert missing_exc.value.code == "ENCRYPTION_NOT_CONFIGURED"
        assert plaintext_account not in missing_exc.value.message

        # Invalid Fernet key fails closed cleanly without leaking plaintext
        invalid_key = "not-a-valid-fernet-key"
        with pytest.raises(AppException) as invalid_exc:
            encrypt_bank_account_number(plaintext_account, settings=Settings(field_encryption_key=invalid_key))
        assert invalid_exc.value.status_code == 500
        assert invalid_exc.value.code == "ENCRYPTION_KEY_INVALID"
        assert plaintext_account not in invalid_exc.value.message
        assert invalid_key not in invalid_exc.value.message

        # Stable configured key survives application restart & decrypts previously encrypted values
        fernet_key = Fernet.generate_key().decode("ascii")
        monkeypatch.setenv("FIELD_ENCRYPTION_KEY", fernet_key)
        get_settings.cache_clear()
        settings_before_restart = get_settings()
        encrypted = encrypt_bank_account_number(plaintext_account, settings=settings_before_restart)
        assert encrypted != plaintext_account
        assert plaintext_account not in encrypted

        # Simulate restart by clearing cached settings and loading fresh Settings from environment
        get_settings.cache_clear()
        settings_after_restart = get_settings()
        assert decrypt_bank_account_number(encrypted, settings=settings_after_restart) == plaintext_account

        # Wrong key fails decryption safely without exposing plaintext or keys
        wrong_key = Fernet.generate_key().decode("ascii")
        with pytest.raises(AppException) as decrypt_exc:
            decrypt_bank_account_number(
                encrypted,
                settings=settings_after_restart.model_copy(update={"field_encryption_key": wrong_key}),
            )
        assert decrypt_exc.value.status_code == 500
        assert decrypt_exc.value.code == "ENCRYPTION_DECRYPT_FAILED"
        assert plaintext_account not in decrypt_exc.value.message
        assert fernet_key not in decrypt_exc.value.message
        assert wrong_key not in decrypt_exc.value.message
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
