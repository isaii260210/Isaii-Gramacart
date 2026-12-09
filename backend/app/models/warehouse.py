"""Warehouses, zones, bins, inbound ASNs, lots, balances, ledger & reservations models."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, TimestampMixin, default_uuid

if TYPE_CHECKING:
    from app.models.geography import WarehouseServiceability
    from app.models.users import WarehouseStaffAssignment


class Warehouse(Base, TimestampMixin):
    __tablename__ = "warehouses"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    address_line1: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    pincode_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pincodes.id", ondelete="RESTRICT"), nullable=False
    )
    contact_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    zones: Mapped[list[WarehouseZone]] = relationship(back_populates="warehouse", cascade="all, delete-orphan")
    bins: Mapped[list[WarehouseBin]] = relationship(back_populates="warehouse", cascade="all, delete-orphan")
    staff_assignments: Mapped[list[WarehouseStaffAssignment]] = relationship(
        back_populates="warehouse", cascade="all, delete-orphan"
    )
    serviceability_entries: Mapped[list[WarehouseServiceability]] = relationship(
        back_populates="warehouse", cascade="all, delete-orphan"
    )


class WarehouseZone(Base, TimestampMixin):
    __tablename__ = "warehouse_zones"
    __table_args__ = (
        CheckConstraint(
            "zone_type IN ('receiving', 'storage', 'cold_storage', 'quarantine', 'packing', 'dispatch')",
            name="chk_warehouse_zones_type",
        ),
        UniqueConstraint("warehouse_id", "code", name="uq_warehouse_zones_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    zone_type: Mapped[str] = mapped_column(String(30), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    warehouse: Mapped[Warehouse] = relationship(back_populates="zones")
    bins: Mapped[list[WarehouseBin]] = relationship(back_populates="zone", cascade="all, delete-orphan")


class WarehouseBin(Base, TimestampMixin):
    __tablename__ = "warehouse_bins"
    __table_args__ = (
        CheckConstraint("max_weight_kg IS NULL OR max_weight_kg > 0", name="chk_warehouse_bins_max_weight"),
        UniqueConstraint("warehouse_id", "bin_code", name="uq_warehouse_bins_code"),
        UniqueConstraint("id", "warehouse_id", name="uq_warehouse_bins_id_warehouse"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False
    )
    zone_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouse_zones.id", ondelete="CASCADE"), nullable=False
    )
    bin_code: Mapped[str] = mapped_column(String(40), nullable=False)
    is_pickable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    max_weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    warehouse: Mapped[Warehouse] = relationship(back_populates="bins")
    zone: Mapped[WarehouseZone] = relationship(back_populates="bins")


class InboundShipment(Base, TimestampMixin):
    __tablename__ = "inbound_shipments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'submitted', 'in_transit', 'arrived', 'inspecting', "
            "'received_partial', 'received_complete', 'cancelled')",
            name="chk_inbound_shipments_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    asn_number: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="RESTRICT"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    carrier_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tracking_reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    expected_arrival_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    items: Mapped[list[InboundShipmentItem]] = relationship(
        back_populates="inbound_shipment", cascade="all, delete-orphan"
    )


class InboundShipmentItem(Base, TimestampMixin):
    __tablename__ = "inbound_shipment_items"
    __table_args__ = (
        CheckConstraint("expected_qty > 0", name="chk_inbound_items_expected"),
        CheckConstraint("received_good_qty >= 0", name="chk_inbound_items_good"),
        CheckConstraint("received_damaged_qty >= 0", name="chk_inbound_items_damaged"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    inbound_shipment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inbound_shipments.id", ondelete="CASCADE"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False
    )
    production_order_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("production_orders.id", ondelete="SET NULL"), nullable=True
    )
    seller_batch_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    received_good_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    received_damaged_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    inspection_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    inbound_shipment: Mapped[InboundShipment] = relationship(back_populates="items")


class InventoryLot(Base, TimestampMixin):
    __tablename__ = "inventory_lots"
    __table_args__ = (
        CheckConstraint(
            "qc_status IN ('pending', 'passed', 'quarantined', 'expired', 'damaged')",
            name="chk_inventory_lots_qc",
        ),
        UniqueConstraint("id", "seller_id", "variant_id", "warehouse_id", name="uq_inventory_lots_ownership"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    lot_number: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="RESTRICT"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    inbound_shipment_item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inbound_shipment_items.id", ondelete="SET NULL"), nullable=True
    )
    manufactured_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    qc_status: Mapped[str] = mapped_column(String(20), nullable=False, default="passed")


class InventoryBalance(Base, TimestampMixin):
    __tablename__ = "inventory_balances"
    __table_args__ = (
        CheckConstraint("qty_on_hand >= 0", name="chk_inventory_balances_on_hand"),
        CheckConstraint("qty_reserved >= 0 AND qty_reserved <= qty_on_hand", name="chk_inventory_balances_reserved"),
        UniqueConstraint(
            "seller_id", "variant_id", "warehouse_id", "bin_id", "lot_id", name="uq_inventory_balances_key"
        ),
        ForeignKeyConstraint(
            ["bin_id", "warehouse_id"],
            ["warehouse_bins.id", "warehouse_bins.warehouse_id"],
            ondelete="RESTRICT",
            name="fk_inventory_balances_bin_warehouse",
        ),
        ForeignKeyConstraint(
            ["lot_id", "seller_id", "variant_id", "warehouse_id"],
            [
                "inventory_lots.id",
                "inventory_lots.seller_id",
                "inventory_lots.variant_id",
                "inventory_lots.warehouse_id",
            ],
            ondelete="RESTRICT",
            name="fk_inventory_balances_lot_ownership",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="RESTRICT"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    bin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouse_bins.id", ondelete="RESTRICT"), nullable=False
    )
    lot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inventory_lots.id", ondelete="RESTRICT"), nullable=False
    )
    qty_on_hand: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    qty_reserved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class InventoryMovement(Base, CreatedAtMixin):
    __tablename__ = "inventory_movements"
    __table_args__ = (
        CheckConstraint(
            "movement_type IN ('inbound_receive', 'putaway_in', 'putaway_out', "
            "'bin_transfer_in', 'bin_transfer_out', 'reserve', 'release_reservation', "
            "'pick_dispatch', 'return_restock', 'damage_writeoff', 'cycle_count_adjustment')",
            name="chk_inventory_movements_type",
        ),
        CheckConstraint("balance_on_hand_after >= 0", name="chk_inventory_movements_on_hand_after"),
        CheckConstraint(
            "balance_reserved_after >= 0 AND balance_reserved_after <= balance_on_hand_after",
            name="chk_inventory_movements_reserved_after",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    inventory_balance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inventory_balances.id", ondelete="RESTRICT"), nullable=False
    )
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="RESTRICT"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    bin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouse_bins.id", ondelete="RESTRICT"), nullable=False
    )
    lot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inventory_lots.id", ondelete="RESTRICT"), nullable=False
    )
    movement_type: Mapped[str] = mapped_column(String(30), nullable=False)
    qty_on_hand_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    qty_reserved_delta: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    balance_on_hand_after: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_reserved_after: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_type: Mapped[str] = mapped_column(String(40), nullable=False)
    reference_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    performed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )


class StockReservation(Base, TimestampMixin):
    __tablename__ = "stock_reservations"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_stock_reservations_qty"),
        CheckConstraint(
            "status IN ('active', 'committed', 'picked', 'released', 'expired')",
            name="chk_stock_reservations_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    order_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("order_items.id", ondelete="CASCADE"), nullable=False
    )
    inventory_balance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inventory_balances.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="active")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    release_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
