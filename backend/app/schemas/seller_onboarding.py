"""Pydantic schemas for seller KYC onboarding, private documents, and admin approval."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import OrmBaseModel

SellerType = Literal[
    "individual_artisan",
    "fpo_cooperative",
    "shg_collective",
    "msme_manufacturer",
    "wholesaler",
]
DocumentType = Literal[
    "pan_card",
    "gst_certificate",
    "udyam_certificate",
    "fssai_license",
    "bank_cancelled_cheque",
    "aadhaar_masked",
    "fpo_registration",
    "other",
]
AllowedMimeType = Literal["application/pdf", "image/jpeg", "image/png", "image/webp"]
SellerDecision = Literal["under_review", "approved", "rejected", "suspended"]
DocumentVerificationDecision = Literal["verified", "rejected"]


class SellerOnboardingUpsertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_name: str = Field(..., min_length=2, max_length=200)
    legal_name: str = Field(..., min_length=2, max_length=200)
    seller_type: SellerType
    gstin: str | None = Field(default=None, max_length=15)
    pan_number: str = Field(..., pattern=r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$")
    udyam_registration_no: str | None = Field(default=None, max_length=30)
    fssai_license_no: str | None = Field(default=None, max_length=20)
    bank_account_holder: str = Field(..., min_length=2, max_length=150)
    bank_account_number: str | None = Field(default=None, pattern=r"^[0-9]{9,18}$")
    bank_ifsc_code: str = Field(..., pattern=r"^[A-Z]{4}0[A-Z0-9]{6}$")
    origin_address: str = Field(..., min_length=5, max_length=1000)
    origin_pincode_id: uuid.UUID

    @field_validator("pan_number", "bank_ifsc_code", mode="before")
    @classmethod
    def normalize_upper_codes(cls, value: str) -> str:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("gstin", mode="before")
    @classmethod
    def normalize_gstin(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None

    @field_validator("gstin")
    @classmethod
    def validate_gstin_regex(cls, value: str | None) -> str | None:
        import re

        if value is not None and not re.match(
            r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$", value
        ):
            raise ValueError("Invalid 15-character Indian GSTIN format.")
        return value


class SellerUploadUrlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_type: DocumentType
    filename: str = Field(..., min_length=1, max_length=255)
    mime_type: AllowedMimeType
    file_size_bytes: int = Field(..., gt=0, le=10 * 1024 * 1024)


class SellerUploadUrlResponse(BaseModel):
    storage_bucket: str
    storage_path: str
    upload_url: str
    expires_in: int


class SellerDocumentRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_type: DocumentType
    storage_path: str = Field(..., min_length=5, max_length=500)
    original_filename: str = Field(..., min_length=1, max_length=255)
    mime_type: AllowedMimeType
    file_size_bytes: int = Field(..., gt=0, le=10 * 1024 * 1024)


class SellerDocumentDetail(OrmBaseModel):
    id: uuid.UUID
    document_type: str
    storage_bucket: str
    storage_path: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    verification_status: str
    reviewer_notes: str | None
    reviewed_at: datetime | None
    created_at: datetime


class SellerStatusHistoryItem(OrmBaseModel):
    id: uuid.UUID
    from_status: str | None
    to_status: str
    reason: str | None
    created_at: datetime


class SellerSignedDownloadResponse(BaseModel):
    document_id: uuid.UUID
    storage_bucket: str
    storage_path: str
    download_url: str
    expires_in: int


class SellerOnboardingDetailResponse(BaseModel):
    id: uuid.UUID
    business_name: str
    legal_name: str
    seller_type: str
    gstin: str | None
    pan_number: str
    udyam_registration_no: str | None
    fssai_license_no: str | None
    bank_account_holder: str
    bank_account_number_last4: str
    bank_ifsc_code: str
    origin_address: str
    origin_pincode_id: uuid.UUID
    onboarding_status: str
    rejection_reason: str | None
    approved_at: datetime | None
    documents: list[SellerDocumentDetail]
    status_history: list[SellerStatusHistoryItem]


class AdminSellerListItem(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    applicant_name: str
    applicant_email: str
    business_name: str
    legal_name: str
    seller_type: str
    onboarding_status: str
    document_count: int
    created_at: datetime
    updated_at: datetime


class AdminSellerDetailResponse(SellerOnboardingDetailResponse):
    user_id: uuid.UUID
    applicant_name: str
    applicant_email: str
    applicant_phone: str | None


class AdminDocumentReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verification_status: DocumentVerificationDecision
    reviewer_notes: str | None = Field(default=None, max_length=2000)


class AdminSellerDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: SellerDecision
    reason: str | None = Field(default=None, max_length=2000)
