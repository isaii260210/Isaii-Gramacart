"""Service layer for seller KYC onboarding, private document URLs, and admin approval."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.core.exceptions import AppException
from app.core.storage import (
    ALLOWED_DOCUMENT_MIME_TYPES,
    MAX_DOCUMENT_SIZE_BYTES,
    StorageClient,
    encrypt_bank_account_number,
)
from app.models.sellers import Seller, SellerDocument, SellerStatusHistory
from app.repositories.geography_repository import GeographyRepository
from app.repositories.seller_repository import SellerRepository
from app.schemas.seller_onboarding import (
    AdminDocumentReviewRequest,
    AdminSellerDecisionRequest,
    AdminSellerDetailResponse,
    AdminSellerListItem,
    SellerDocumentDetail,
    SellerDocumentRegisterRequest,
    SellerOnboardingDetailResponse,
    SellerOnboardingUpsertRequest,
    SellerSignedDownloadResponse,
    SellerStatusHistoryItem,
    SellerUploadUrlRequest,
    SellerUploadUrlResponse,
)

BUCKET_NAME = "seller-documents"
EDITABLE_STATUSES = {"draft", "submitted", "rejected"}
FILENAME_CLEAN_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _sanitize_filename(filename: str) -> str:
    leaf = filename.replace("\\", "/").split("/")[-1].strip()
    cleaned = FILENAME_CLEAN_RE.sub("_", leaf).strip("._")
    if not cleaned:
        return "document.bin"
    return cleaned[:120]


def _required_document_types(seller: Seller) -> set[str]:
    required = {"pan_card", "bank_cancelled_cheque"}
    if seller.gstin:
        required.add("gst_certificate")
    return required


class SellerOnboardingService:
    """Enforces seller KYC validation, private bucket isolation, and admin-only role grants."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.sellers = SellerRepository(db)
        self.geography = GeographyRepository(db)

    def _to_detail_response(self, seller: Seller) -> SellerOnboardingDetailResponse:
        return SellerOnboardingDetailResponse(
            id=seller.id,
            business_name=seller.business_name,
            legal_name=seller.legal_name,
            seller_type=seller.seller_type,
            gstin=seller.gstin,
            pan_number=seller.pan_number,
            udyam_registration_no=seller.udyam_registration_no,
            fssai_license_no=seller.fssai_license_no,
            bank_account_holder=seller.bank_account_holder,
            bank_account_number_last4=seller.bank_account_number_last4,
            bank_ifsc_code=seller.bank_ifsc_code,
            origin_address=seller.origin_address,
            origin_pincode_id=seller.origin_pincode_id,
            onboarding_status=seller.onboarding_status,
            rejection_reason=seller.rejection_reason,
            approved_at=seller.approved_at,
            documents=[
                SellerDocumentDetail.model_validate(d)
                for d in sorted(seller.documents, key=lambda doc: doc.created_at)
            ],
            status_history=[
                SellerStatusHistoryItem.model_validate(h)
                for h in sorted(seller.status_history, key=lambda hist: hist.created_at, reverse=True)
            ],
        )

    def _to_admin_detail_response(self, seller: Seller) -> AdminSellerDetailResponse:
        base = self._to_detail_response(seller)
        return AdminSellerDetailResponse(
            **base.model_dump(),
            user_id=seller.user_id,
            applicant_name=seller.user.full_name,
            applicant_email=seller.user.email,
            applicant_phone=seller.user.phone,
        )

    def get_my_status(self, ctx: AuthContext) -> SellerOnboardingDetailResponse:
        seller = self.sellers.get_by_user_id(ctx.profile.id)
        if seller is None:
            raise AppException(
                404,
                "SELLER_PROFILE_NOT_FOUND",
                "No seller onboarding profile exists for this account yet.",
            )
        return self._to_detail_response(seller)

    def upsert_onboarding(
        self,
        ctx: AuthContext,
        payload: SellerOnboardingUpsertRequest,
    ) -> SellerOnboardingDetailResponse:
        if self.geography.get_pincode_by_id(payload.origin_pincode_id) is None:
            raise AppException(404, "PINCODE_NOT_FOUND", "Origin PIN code was not found.")

        if payload.gstin:
            gst_owner = self.sellers.get_by_gstin(payload.gstin)
            if gst_owner is not None and gst_owner.user_id != ctx.profile.id:
                raise AppException(409, "GSTIN_ALREADY_EXISTS", "This GSTIN is already registered to another seller.")

        existing = self.sellers.get_by_user_id(ctx.profile.id)
        if existing is None:
            if not payload.bank_account_number:
                raise AppException(
                    422,
                    "BANK_ACCOUNT_REQUIRED",
                    "Bank account number is required when creating a seller onboarding application.",
                )
            encrypted_acct = encrypt_bank_account_number(payload.bank_account_number)
            seller = Seller(
                user_id=ctx.profile.id,
                business_name=payload.business_name.strip(),
                legal_name=payload.legal_name.strip(),
                seller_type=payload.seller_type,
                gstin=payload.gstin,
                pan_number=payload.pan_number,
                udyam_registration_no=payload.udyam_registration_no.strip() if payload.udyam_registration_no else None,
                fssai_license_no=payload.fssai_license_no.strip() if payload.fssai_license_no else None,
                bank_account_holder=payload.bank_account_holder.strip(),
                bank_account_number_last4=payload.bank_account_number[-4:],
                bank_account_number_encrypted=encrypted_acct,
                bank_ifsc_code=payload.bank_ifsc_code,
                origin_address=payload.origin_address.strip(),
                origin_pincode_id=payload.origin_pincode_id,
                onboarding_status="draft",
            )
            self.sellers.create_seller(seller)
            self.sellers.add_status_history(
                SellerStatusHistory(
                    seller_id=seller.id,
                    from_status=None,
                    to_status="draft",
                    reason="Seller onboarding draft initialized.",
                    changed_by=ctx.profile.id,
                )
            )
            self.db.commit()
            loaded = self.sellers.get_by_id(seller.id)
            assert loaded is not None
            return self._to_detail_response(loaded)

        if existing.onboarding_status not in EDITABLE_STATUSES:
            raise AppException(
                409,
                "ONBOARDING_LOCKED",
                f"Seller onboarding cannot be modified while status is '{existing.onboarding_status}'.",
            )

        existing.business_name = payload.business_name.strip()
        existing.legal_name = payload.legal_name.strip()
        existing.seller_type = payload.seller_type
        existing.gstin = payload.gstin
        existing.pan_number = payload.pan_number
        existing.udyam_registration_no = payload.udyam_registration_no.strip() if payload.udyam_registration_no else None
        existing.fssai_license_no = payload.fssai_license_no.strip() if payload.fssai_license_no else None
        existing.bank_account_holder = payload.bank_account_holder.strip()
        existing.bank_ifsc_code = payload.bank_ifsc_code
        existing.origin_address = payload.origin_address.strip()
        existing.origin_pincode_id = payload.origin_pincode_id

        if payload.bank_account_number:
            existing.bank_account_number_encrypted = encrypt_bank_account_number(payload.bank_account_number)
            existing.bank_account_number_last4 = payload.bank_account_number[-4:]

        if existing.onboarding_status == "rejected":
            existing.onboarding_status = "draft"
            existing.rejection_reason = None
            self.sellers.add_status_history(
                SellerStatusHistory(
                    seller_id=existing.id,
                    from_status="rejected",
                    to_status="draft",
                    reason="Seller updated application details after rejection.",
                    changed_by=ctx.profile.id,
                )
            )

        self.db.commit()
        loaded = self.sellers.get_by_id(existing.id)
        assert loaded is not None
        return self._to_detail_response(loaded)

    def create_document_upload_url(
        self,
        ctx: AuthContext,
        payload: SellerUploadUrlRequest,
        storage_client: StorageClient,
    ) -> SellerUploadUrlResponse:
        seller = self.sellers.get_by_user_id(ctx.profile.id)
        if seller is None:
            raise AppException(
                404,
                "SELLER_PROFILE_NOT_FOUND",
                "Create your seller onboarding draft before requesting document upload URLs.",
            )
        if seller.onboarding_status not in EDITABLE_STATUSES:
            raise AppException(
                409,
                "ONBOARDING_LOCKED",
                f"Documents cannot be uploaded while onboarding status is '{seller.onboarding_status}'.",
            )

        safe_name = _sanitize_filename(payload.filename)
        storage_path = f"{seller.id}/{uuid.uuid4().hex}_{safe_name}"
        upload_url = storage_client.create_signed_upload_url(
            BUCKET_NAME,
            storage_path,
            expires_in=120,
        )
        return SellerUploadUrlResponse(
            storage_bucket=BUCKET_NAME,
            storage_path=storage_path,
            upload_url=upload_url,
            expires_in=120,
        )

    def register_document(
        self,
        ctx: AuthContext,
        payload: SellerDocumentRegisterRequest,
        storage_client: StorageClient,
    ) -> SellerDocumentDetail:
        seller = self.sellers.get_by_user_id(ctx.profile.id)
        if seller is None:
            raise AppException(
                404,
                "SELLER_PROFILE_NOT_FOUND",
                "Create your seller onboarding draft before registering KYC documents.",
            )
        if seller.onboarding_status not in EDITABLE_STATUSES:
            raise AppException(
                409,
                "ONBOARDING_LOCKED",
                f"Documents cannot be registered while onboarding status is '{seller.onboarding_status}'.",
            )

        normalized_path = payload.storage_path.strip().lstrip("/")
        if (
            not normalized_path.startswith(f"{seller.id}/")
            or ".." in normalized_path
            or "\\" in normalized_path
        ):
            raise AppException(
                422,
                "INVALID_STORAGE_PATH",
                "Document storage_path must reside strictly inside your own seller folder.",
            )
        if self.sellers.get_document_by_path(normalized_path) is not None:
            raise AppException(409, "DOCUMENT_ALREADY_REGISTERED", "This storage path is already registered.")

        obj_meta = storage_client.get_object_metadata(BUCKET_NAME, normalized_path)
        if obj_meta.size_bytes <= 0 or obj_meta.size_bytes > MAX_DOCUMENT_SIZE_BYTES:
            raise AppException(
                422,
                "INVALID_FILE_SIZE",
                "Uploaded document must be non-empty and at most 10 MB.",
            )
        if obj_meta.content_type not in ALLOWED_DOCUMENT_MIME_TYPES:
            raise AppException(
                422,
                "INVALID_FILE_TYPE",
                "Uploaded document MIME type is not allowed (permitted: PDF, JPEG, PNG, WebP).",
            )

        doc = SellerDocument(
            seller_id=seller.id,
            document_type=payload.document_type,
            storage_bucket=BUCKET_NAME,
            storage_path=normalized_path,
            original_filename=_sanitize_filename(payload.original_filename),
            mime_type=obj_meta.content_type,
            file_size_bytes=obj_meta.size_bytes,
            verification_status="pending",
        )
        self.sellers.create_document(doc)
        self.db.commit()
        self.db.refresh(doc)
        return SellerDocumentDetail.model_validate(doc)

    def get_document_download_url(
        self,
        ctx: AuthContext,
        document_id: uuid.UUID,
        storage_client: StorageClient,
    ) -> SellerSignedDownloadResponse:
        doc = self.sellers.get_document_by_id(document_id)
        if doc is None:
            raise AppException(404, "DOCUMENT_NOT_FOUND", "Seller document not found.")

        seller = self.sellers.get_by_id(doc.seller_id)
        is_owner = seller is not None and seller.user_id == ctx.profile.id
        if not (is_owner or ctx.has_role("admin")):
            raise AppException(
                403,
                "DOCUMENT_ACCESS_DENIED",
                "You are not authorized to access this private seller document.",
            )

        signed_url = storage_client.create_signed_download_url(
            doc.storage_bucket,
            doc.storage_path,
            expires_in=60,
        )
        return SellerSignedDownloadResponse(
            document_id=doc.id,
            storage_bucket=doc.storage_bucket,
            storage_path=doc.storage_path,
            download_url=signed_url,
            expires_in=60,
        )

    def submit_onboarding(self, ctx: AuthContext) -> SellerOnboardingDetailResponse:
        seller = self.sellers.get_by_user_id(ctx.profile.id)
        if seller is None:
            raise AppException(
                404,
                "SELLER_PROFILE_NOT_FOUND",
                "Create your seller onboarding draft before submitting for verification.",
            )
        if seller.onboarding_status in {"submitted", "under_review"}:
            raise AppException(
                409,
                "ONBOARDING_ALREADY_SUBMITTED",
                "Your seller application is already submitted for Admin review.",
            )
        if seller.onboarding_status not in {"draft", "rejected"}:
            raise AppException(
                409,
                "ONBOARDING_LOCKED",
                f"Cannot submit application from status '{seller.onboarding_status}'.",
            )

        uploaded_types = {doc.document_type for doc in seller.documents}
        missing = sorted(_required_document_types(seller) - uploaded_types)
        if missing:
            raise AppException(
                422,
                "MISSING_REQUIRED_DOCUMENTS",
                f"Missing required KYC document(s): {', '.join(missing)}.",
            )

        prev_status = seller.onboarding_status
        seller.onboarding_status = "submitted"
        seller.rejection_reason = None
        self.sellers.add_status_history(
            SellerStatusHistory(
                seller_id=seller.id,
                from_status=prev_status,
                to_status="submitted",
                reason="Submitted by seller for Admin verification.",
                changed_by=ctx.profile.id,
            )
        )
        self.db.commit()
        loaded = self.sellers.get_by_id(seller.id)
        assert loaded is not None
        return self._to_detail_response(loaded)

    # -------------------------------------------------------------------------
    # Admin KYC Review & Approval
    # -------------------------------------------------------------------------

    def list_sellers_for_admin(
        self,
        *,
        onboarding_status: str | None = None,
    ) -> list[AdminSellerListItem]:
        rows = self.sellers.list_sellers(onboarding_status=onboarding_status)
        return [
            AdminSellerListItem(
                id=s.id,
                user_id=s.user_id,
                applicant_name=s.user.full_name,
                applicant_email=s.user.email,
                business_name=s.business_name,
                legal_name=s.legal_name,
                seller_type=s.seller_type,
                onboarding_status=s.onboarding_status,
                document_count=len(s.documents),
                created_at=s.created_at,
                updated_at=s.updated_at,
            )
            for s in rows
        ]

    def get_seller_detail_for_admin(self, seller_id: uuid.UUID) -> AdminSellerDetailResponse:
        seller = self.sellers.get_by_id(seller_id)
        if seller is None:
            raise AppException(404, "SELLER_NOT_FOUND", "Seller application not found.")
        return self._to_admin_detail_response(seller)

    def review_document(
        self,
        ctx: AuthContext,
        seller_id: uuid.UUID,
        document_id: uuid.UUID,
        payload: AdminDocumentReviewRequest,
    ) -> SellerDocumentDetail:
        doc = self.sellers.get_document_by_id(document_id)
        if doc is None or doc.seller_id != seller_id:
            raise AppException(404, "DOCUMENT_NOT_FOUND", "Seller document not found for this seller.")
        if payload.verification_status == "rejected" and not (
            payload.reviewer_notes and payload.reviewer_notes.strip()
        ):
            raise AppException(
                422,
                "REVIEWER_NOTES_REQUIRED",
                "reviewer_notes are required when rejecting a KYC document.",
            )

        doc.verification_status = payload.verification_status
        doc.reviewer_notes = payload.reviewer_notes.strip() if payload.reviewer_notes else None
        doc.reviewed_by = ctx.profile.id
        doc.reviewed_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(doc)
        return SellerDocumentDetail.model_validate(doc)

    def decide_seller(
        self,
        ctx: AuthContext,
        seller_id: uuid.UUID,
        payload: AdminSellerDecisionRequest,
    ) -> AdminSellerDetailResponse:
        seller = self.sellers.get_by_id(seller_id)
        if seller is None:
            raise AppException(404, "SELLER_NOT_FOUND", "Seller application not found.")

        reason_clean = payload.reason.strip() if payload.reason else None
        if payload.decision in {"rejected", "suspended"} and not reason_clean:
            raise AppException(
                422,
                "DECISION_REASON_REQUIRED",
                f"A reason is required when marking a seller '{payload.decision}'.",
            )

        prev_status = seller.onboarding_status
        if payload.decision == "approved":
            if prev_status == "draft":
                raise AppException(
                    400,
                    "SELLER_NOT_SUBMITTED",
                    "Seller must submit onboarding and required KYC documents before approval.",
                )
            uploaded_types = {doc.document_type for doc in seller.documents}
            missing = sorted(_required_document_types(seller) - uploaded_types)
            if missing:
                raise AppException(
                    400,
                    "MISSING_REQUIRED_DOCUMENTS",
                    f"Cannot approve seller missing required KYC document(s): {', '.join(missing)}.",
                )
            seller.onboarding_status = "approved"
            seller.approved_by = ctx.profile.id
            seller.approved_at = datetime.now(timezone.utc)
            seller.rejection_reason = None
            self.sellers.set_seller_role_active(
                user_id=seller.user_id,
                is_active=True,
                assigned_by=ctx.profile.id,
            )
        elif payload.decision == "under_review":
            if prev_status == "draft":
                raise AppException(
                    400,
                    "SELLER_NOT_SUBMITTED",
                    "Draft seller applications cannot be moved to under_review before submission.",
                )
            seller.onboarding_status = "under_review"
        else:
            seller.onboarding_status = payload.decision
            seller.rejection_reason = reason_clean
            self.sellers.set_seller_role_active(
                user_id=seller.user_id,
                is_active=False,
                assigned_by=ctx.profile.id,
            )

        self.sellers.add_status_history(
            SellerStatusHistory(
                seller_id=seller.id,
                from_status=prev_status,
                to_status=payload.decision,
                reason=reason_clean,
                changed_by=ctx.profile.id,
            )
        )
        self.db.commit()
        loaded = self.sellers.get_by_id(seller.id)
        assert loaded is not None
        return self._to_admin_detail_response(loaded)
