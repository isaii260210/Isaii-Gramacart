"""Users, roles, warehouse staff assignments, and addresses SQLAlchemy models."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, TimestampMixin, default_uuid

if TYPE_CHECKING:
    from app.models.geography import Pincode
    from app.models.sellers import Seller
    from app.models.warehouse import Warehouse


class UserProfile(Base, TimestampMixin):
    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint("preferred_language IN ('en', 'ta', 'hi')", name="chk_user_profiles_language"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("auth.users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=True)
    preferred_language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    avatar_storage_path: Mapped[str | None] = mapped_column(Text, nullable=True)

    roles: Mapped[list[UserRole]] = relationship(
        back_populates="user", foreign_keys="UserRole.user_id", cascade="all, delete-orphan"
    )
    addresses: Mapped[list[UserAddress]] = relationship(back_populates="user", cascade="all, delete-orphan")
    warehouse_assignments: Mapped[list[WarehouseStaffAssignment]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    seller_profile: Mapped[Seller | None] = relationship(
        back_populates="user", foreign_keys="Seller.user_id", uselist=False
    )


class UserRole(Base, CreatedAtMixin):
    __tablename__ = "user_roles"
    __table_args__ = (
        CheckConstraint(
            "role IN ('customer', 'seller', 'admin', 'warehouse_staff')",
            name="chk_user_roles_role",
        ),
        UniqueConstraint("user_id", "role", name="uq_user_roles_user_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(30), nullable=False)
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    user: Mapped[UserProfile] = relationship(back_populates="roles", foreign_keys=[user_id])


class WarehouseStaffAssignment(Base, TimestampMixin):
    __tablename__ = "warehouse_staff_assignments"
    __table_args__ = (
        CheckConstraint(
            "staff_role IN ('manager', 'receiver', 'picker', 'packer', 'operator')",
            name="chk_warehouse_staff_role",
        ),
        UniqueConstraint("user_id", "warehouse_id", name="uq_warehouse_staff_assignment"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False
    )
    staff_role: Mapped[str] = mapped_column(String(30), nullable=False, default="operator")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    user: Mapped[UserProfile] = relationship(back_populates="warehouse_assignments")
    warehouse: Mapped[Warehouse] = relationship(back_populates="staff_assignments")


class UserAddress(Base, TimestampMixin):
    __tablename__ = "user_addresses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False
    )
    label: Mapped[str] = mapped_column(String(50), nullable=False, default="Home")
    recipient_name: Mapped[str] = mapped_column(String(150), nullable=False)
    recipient_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    address_line1: Mapped[str] = mapped_column(String(255), nullable=False)
    address_line2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    landmark: Mapped[str | None] = mapped_column(String(150), nullable=True)
    city_or_village: Mapped[str] = mapped_column(String(120), nullable=False)
    pincode_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pincodes.id", ondelete="RESTRICT"), nullable=False
    )
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    user: Mapped[UserProfile] = relationship(back_populates="addresses")
    pincode: Mapped[Pincode] = relationship(back_populates="addresses")
