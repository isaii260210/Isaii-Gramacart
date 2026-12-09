"""Geography SQLAlchemy models (states, districts, pincodes, warehouse_serviceability)."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, default_uuid

if TYPE_CHECKING:
    from app.models.users import UserAddress
    from app.models.warehouse import Warehouse


class State(Base, TimestampMixin):
    __tablename__ = "states"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    code: Mapped[str] = mapped_column(String(10), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    gst_state_code: Mapped[str] = mapped_column(String(2), nullable=False, unique=True)
    is_launch_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    districts: Mapped[list[District]] = relationship(back_populates="state")


class District(Base, TimestampMixin):
    __tablename__ = "districts"
    __table_args__ = (UniqueConstraint("state_id", "name", name="uq_districts_state_name"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    state_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("states.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    state: Mapped[State] = relationship(back_populates="districts")
    pincodes: Mapped[list[Pincode]] = relationship(back_populates="district")
    serviceability_entries: Mapped[list[WarehouseServiceability]] = relationship(back_populates="district")


class Pincode(Base, TimestampMixin):
    __tablename__ = "pincodes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    code: Mapped[str] = mapped_column(String(6), nullable=False, unique=True)
    district_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("districts.id", ondelete="RESTRICT"), nullable=False
    )
    locality_name: Mapped[str] = mapped_column(String(150), nullable=False)
    is_serviceable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    district: Mapped[District] = relationship(back_populates="pincodes")
    addresses: Mapped[list[UserAddress]] = relationship(back_populates="pincode")


class WarehouseServiceability(Base, TimestampMixin):
    __tablename__ = "warehouse_serviceability"
    __table_args__ = (
        CheckConstraint("priority >= 1", name="chk_ws_priority"),
        CheckConstraint("estimated_delivery_days >= 1", name="chk_ws_delivery_days"),
        CheckConstraint("base_shipping_fee >= 0", name="chk_ws_shipping_fee"),
        UniqueConstraint("warehouse_id", "district_id", name="uq_warehouse_serviceability"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False
    )
    district_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("districts.id", ondelete="CASCADE"), nullable=False
    )
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    estimated_delivery_days: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    base_shipping_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    warehouse: Mapped[Warehouse] = relationship(back_populates="serviceability_entries")
    district: Mapped[District] = relationship(back_populates="serviceability_entries")
