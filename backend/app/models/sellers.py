"""Seller onboarding, KYC documents, and audit status history SQLAlchemy models."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, TimestampMixin, default_uuid

if TYPE_CHECKING:
    from app.models.catalog import SellerListing
    from app.models.users import UserProfile


class Seller(Base, TimestampMixin):
    __tablename__ = "sellers"
    __table_args__ = (
        CheckConstraint(
            "seller_type IN ('individual_artisan', 'fpo_cooperative', 'shg_collective', 'msme_manufacturer', 'wholesaler')",
            name="chk_sellers_type",
        ),
        CheckConstraint(
            "onboarding_status IN ('draft', 'submitted', 'under_review', 'approved', 'rejected', 'suspended')",
            name="chk_sellers_onboarding_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    legal_name: Mapped[str] = mapped_column(String(200), nullable=False)
    seller_type: Mapped[str] = mapped_column(String(40), nullable=False)
    gstin: Mapped[str | None] = mapped_column(String(15), nullable=True, unique=True)
    pan_number: Mapped[str] = mapped_column(String(10), nullable=False)
    udyam_registration_no: Mapped[str | None] = mapped_column(String(30), nullable=True)
    fssai_license_no: Mapped[str | None] = mapped_column(String(20), nullable=True)
    bank_account_holder: Mapped[str] = mapped_column(String(150), nullable=False)
    bank_account_number_last4: Mapped[str] = mapped_column(String(4), nullable=False)
    bank_account_number_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    bank_ifsc_code: Mapped[str] = mapped_column(String(11), nullable=False)
    origin_address: Mapped[str] = mapped_column(Text, nullable=False)
    origin_pincode_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pincodes.id", ondelete="RESTRICT"), nullable=False
    )
    onboarding_status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[UserProfile] = relationship(back_populates="seller_profile", foreign_keys=[user_id])
    documents: Mapped[list[SellerDocument]] = relationship(back_populates="seller", cascade="all, delete-orphan")
    status_history: Mapped[list[SellerStatusHistory]] = relationship(
        back_populates="seller", cascade="all, delete-orphan"
    )
    listings: Mapped[list[SellerListing]] = relationship(back_populates="seller", cascade="all, delete-orphan")


class SellerDocument(Base, TimestampMixin):
    __tablename__ = "seller_documents"
    __table_args__ = (
        CheckConstraint(
            "document_type IN ('pan_card', 'gst_certificate', 'udyam_certificate', 'fssai_license', "
            "'bank_cancelled_cheque', 'aadhaar_masked', 'fpo_registration', 'other')",
            name="chk_seller_docs_type",
        ),
        CheckConstraint("file_size_bytes > 0", name="chk_seller_docs_size"),
        CheckConstraint(
            "verification_status IN ('pending', 'verified', 'rejected')",
            name="chk_seller_docs_verification",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    document_type: Mapped[str] = mapped_column(String(40), nullable=False)
    storage_bucket: Mapped[str] = mapped_column(String(100), nullable=False, default="seller-documents")
    storage_path: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    seller: Mapped[Seller] = relationship(back_populates="documents")


class SellerStatusHistory(Base, CreatedAtMixin):
    __tablename__ = "seller_status_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )

    seller: Mapped[Seller] = relationship(back_populates="status_history")
