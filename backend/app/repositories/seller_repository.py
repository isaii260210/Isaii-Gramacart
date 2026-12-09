"""SQLAlchemy repository for seller KYC onboarding, documents, status history, and roles."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.sellers import Seller, SellerDocument, SellerStatusHistory
from app.models.users import UserRole


class SellerRepository:
    """Data-access layer for seller onboarding applications and admin approval."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_user_id(self, user_id: uuid.UUID) -> Seller | None:
        stmt = (
            select(Seller)
            .options(
                joinedload(Seller.user),
                selectinload(Seller.documents),
                selectinload(Seller.status_history),
            )
            .where(Seller.user_id == user_id)
        )
        return self.db.scalar(stmt)

    def get_by_id(self, seller_id: uuid.UUID) -> Seller | None:
        stmt = (
            select(Seller)
            .options(
                joinedload(Seller.user),
                selectinload(Seller.documents),
                selectinload(Seller.status_history),
            )
            .where(Seller.id == seller_id)
        )
        return self.db.scalar(stmt)

    def get_by_gstin(self, gstin: str) -> Seller | None:
        return self.db.scalar(select(Seller).where(Seller.gstin == gstin))

    def list_sellers(self, *, onboarding_status: str | None = None) -> list[Seller]:
        stmt = (
            select(Seller)
            .options(
                joinedload(Seller.user),
                selectinload(Seller.documents),
            )
        )
        if onboarding_status:
            stmt = stmt.where(Seller.onboarding_status == onboarding_status)
        stmt = stmt.order_by(Seller.created_at.desc())
        return list(self.db.scalars(stmt).unique().all())

    def create_seller(self, seller: Seller) -> Seller:
        self.db.add(seller)
        self.db.flush()
        return seller

    def add_status_history(self, entry: SellerStatusHistory) -> SellerStatusHistory:
        self.db.add(entry)
        self.db.flush()
        return entry

    def get_document_by_id(self, document_id: uuid.UUID) -> SellerDocument | None:
        return self.db.get(SellerDocument, document_id)

    def get_document_by_path(self, storage_path: str) -> SellerDocument | None:
        return self.db.scalar(
            select(SellerDocument).where(SellerDocument.storage_path == storage_path)
        )

    def create_document(self, doc: SellerDocument) -> SellerDocument:
        self.db.add(doc)
        self.db.flush()
        return doc

    def set_seller_role_active(
        self,
        *,
        user_id: uuid.UUID,
        is_active: bool,
        assigned_by: uuid.UUID,
    ) -> None:
        """Activate or deactivate the seller role without creating duplicate role rows."""
        existing = self.db.scalar(
            select(UserRole).where(
                UserRole.user_id == user_id,
                UserRole.role == "seller",
            )
        )
        if existing is not None:
            existing.is_active = is_active
            if is_active:
                existing.assigned_by = assigned_by
            self.db.flush()
            return

        if is_active:
            self.db.add(
                UserRole(
                    user_id=user_id,
                    role="seller",
                    assigned_by=assigned_by,
                    is_active=True,
                )
            )
            self.db.flush()
