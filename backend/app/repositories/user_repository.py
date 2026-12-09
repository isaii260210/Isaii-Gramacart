"""SQLAlchemy repository for user profiles, roles, addresses, and seller lookup."""

from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.models.sellers import Seller
from app.models.users import UserAddress, UserProfile, UserRole


class UserRepository:
    """Data-access layer for user accounts and customer-owned addresses."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_profile(self, user_id: uuid.UUID) -> UserProfile | None:
        return self.db.get(UserProfile, user_id)

    def get_profile_by_email(self, email: str) -> UserProfile | None:
        return self.db.scalar(select(UserProfile).where(UserProfile.email == email))

    def get_profile_by_phone(self, phone: str) -> UserProfile | None:
        return self.db.scalar(select(UserProfile).where(UserProfile.phone == phone))

    def create_profile(
        self,
        user_id: uuid.UUID,
        email: str,
        full_name: str,
        phone: str | None,
        preferred_language: str,
    ) -> UserProfile:
        profile = UserProfile(
            id=user_id,
            email=email,
            full_name=full_name,
            phone=phone,
            preferred_language=preferred_language,
            is_active=True,
        )
        self.db.add(profile)
        self.db.flush()
        return profile

    def ensure_customer_role(self, user_id: uuid.UUID) -> UserRole:
        existing = self.db.scalar(
            select(UserRole).where(UserRole.user_id == user_id, UserRole.role == "customer")
        )
        if existing is not None:
            if not existing.is_active:
                existing.is_active = True
                self.db.flush()
            return existing

        role_row = UserRole(user_id=user_id, role="customer", is_active=True)
        self.db.add(role_row)
        self.db.flush()
        return role_row

    def list_active_roles(self, user_id: uuid.UUID) -> list[str]:
        rows = self.db.scalars(
            select(UserRole.role)
            .where(UserRole.user_id == user_id, UserRole.is_active.is_(True))
            .order_by(UserRole.role)
        ).all()
        return list(rows)

    def list_addresses(self, user_id: uuid.UUID) -> list[UserAddress]:
        rows = self.db.scalars(
            select(UserAddress)
            .where(UserAddress.user_id == user_id)
            .order_by(UserAddress.is_default.desc(), UserAddress.created_at.desc())
        ).all()
        return list(rows)

    def get_address_for_user(self, address_id: uuid.UUID, user_id: uuid.UUID) -> UserAddress | None:
        return self.db.scalar(
            select(UserAddress).where(
                UserAddress.id == address_id,
                UserAddress.user_id == user_id,
            )
        )

    def clear_default_addresses(self, user_id: uuid.UUID) -> None:
        self.db.execute(
            update(UserAddress)
            .where(UserAddress.user_id == user_id, UserAddress.is_default.is_(True))
            .values(is_default=False)
        )

    def create_address(self, address: UserAddress) -> UserAddress:
        self.db.add(address)
        self.db.flush()
        self.db.refresh(address)
        return address

    def delete_address(self, address: UserAddress) -> None:
        self.db.delete(address)
        self.db.flush()

    def get_seller_with_details(self, user_id: uuid.UUID) -> Seller | None:
        return self.db.scalar(
            select(Seller)
            .options(selectinload(Seller.documents), selectinload(Seller.status_history))
            .where(Seller.user_id == user_id)
        )
