"""Carts, multi-seller orders, pick tasks, and multi-warehouse shipments models."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, JSONBType, TimestampMixin, default_uuid


class Cart(Base, TimestampMixin):
    __tablename__ = "carts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, unique=True
    )

    items: Mapped[list[CartItem]] = relationship(back_populates="cart", cascade="all, delete-orphan")


class CartItem(Base, TimestampMixin):
    __tablename__ = "cart_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_cart_items_quantity"),
        UniqueConstraint("cart_id", "listing_id", name="uq_cart_items_cart_listing"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    cart_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("carts.id", ondelete="CASCADE"), nullable=False
    )
    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("seller_listings.id", ondelete="CASCADE"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    cart: Mapped[Cart] = relationship(back_populates="items")


class Order(Base, TimestampMixin):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("customer_id", "idempotency_key", name="uq_orders_customer_idempotency"),
        CheckConstraint(
            "status IN ('pending_payment', 'confirmed', 'processing', 'partially_shipped', "
            "'shipped', 'delivered', 'cancelled', 'payment_failed', 'refunded')",
            name="chk_orders_status",
        ),
        CheckConstraint(
            "payment_status IN ('pending', 'authorized', 'paid', 'failed', 'partially_refunded', 'refunded')",
            name="chk_orders_payment_status",
        ),
        CheckConstraint("subtotal_amount >= 0", name="chk_orders_subtotal"),
        CheckConstraint("tax_amount >= 0", name="chk_orders_tax"),
        CheckConstraint("shipping_amount >= 0", name="chk_orders_shipping"),
        CheckConstraint("discount_amount >= 0", name="chk_orders_discount"),
        CheckConstraint("total_amount >= 0", name="chk_orders_total"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    order_number: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    shipping_address_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    delivery_pincode_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pincodes.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending_payment")
    payment_status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    shipping_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="INR")
    placed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    items: Mapped[list[OrderItem]] = relationship(back_populates="order", cascade="all, delete-orphan")
    shipments: Mapped[list[Shipment]] = relationship(back_populates="order")


class OrderItem(Base, TimestampMixin):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_order_items_qty"),
        CheckConstraint("unit_mrp_snapshot > 0", name="chk_order_items_mrp"),
        CheckConstraint("unit_price_snapshot > 0", name="chk_order_items_price"),
        CheckConstraint("gst_rate_snapshot >= 0", name="chk_order_items_gst"),
        CheckConstraint("tax_amount >= 0", name="chk_order_items_tax"),
        CheckConstraint("line_total > 0", name="chk_order_items_line_total"),
        CheckConstraint("commission_rate_snapshot >= 0", name="chk_order_items_comm_rate"),
        CheckConstraint("commission_amount >= 0", name="chk_order_items_comm_amt"),
        CheckConstraint("seller_net_amount >= 0", name="chk_order_items_seller_net"),
        CheckConstraint(
            "fulfilment_status IN ('pending', 'allocated', 'picking', 'packed', "
            "'shipped', 'delivered', 'cancelled', 'returned')",
            name="chk_order_items_fulfilment",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("seller_listings.id", ondelete="RESTRICT"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False
    )
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="RESTRICT"), nullable=False
    )
    product_title_snapshot: Mapped[str] = mapped_column(String(250), nullable=False)
    variant_label_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    sku_snapshot: Mapped[str] = mapped_column(String(64), nullable=False)
    seller_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_mrp_snapshot: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit_price_snapshot: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    gst_rate_snapshot: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    commission_rate_snapshot: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    commission_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    seller_net_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    fulfilment_status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")

    order: Mapped[Order] = relationship(back_populates="items")


class OrderStatusHistory(Base, CreatedAtMixin):
    __tablename__ = "order_status_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )


class PickTask(Base, TimestampMixin):
    __tablename__ = "pick_tasks"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'assigned', 'picking', 'picked', 'cancelled')", name="chk_pick_tasks_status"),
        UniqueConstraint("order_id", "warehouse_id", name="uq_pick_tasks_order_warehouse"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    task_number: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="queued")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    items: Mapped[list[PickTaskItem]] = relationship(back_populates="pick_task", cascade="all, delete-orphan")


class PickTaskItem(Base, TimestampMixin):
    __tablename__ = "pick_task_items"
    __table_args__ = (
        CheckConstraint("qty_to_pick > 0", name="chk_pick_task_items_to_pick"),
        CheckConstraint("qty_picked >= 0 AND qty_picked <= qty_to_pick", name="chk_pick_task_items_picked"),
        CheckConstraint("status IN ('pending', 'picked', 'short_picked')", name="chk_pick_task_items_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    pick_task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pick_tasks.id", ondelete="CASCADE"), nullable=False
    )
    order_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("order_items.id", ondelete="RESTRICT"), nullable=False
    )
    stock_reservation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("stock_reservations.id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    bin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouse_bins.id", ondelete="RESTRICT"), nullable=False
    )
    lot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inventory_lots.id", ondelete="RESTRICT"), nullable=False
    )
    qty_to_pick: Mapped[int] = mapped_column(Integer, nullable=False)
    qty_picked: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    picked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    pick_task: Mapped[PickTask] = relationship(back_populates="items")


class Shipment(Base, TimestampMixin):
    __tablename__ = "shipments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_pack', 'packed', 'ready_for_dispatch', 'dispatched', "
            "'in_transit', 'out_for_delivery', 'delivered', 'delivery_failed', 'returned_to_origin', 'cancelled')",
            name="chk_shipments_status",
        ),
        CheckConstraint("package_weight_grams IS NULL OR package_weight_grams > 0", name="chk_shipments_weight"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    shipment_number: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    pick_task_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("pick_tasks.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending_pack")
    carrier_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    awb_tracking_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    package_weight_grams: Mapped[int | None] = mapped_column(Integer, nullable=True)
    package_dimensions_cm: Mapped[str | None] = mapped_column(String(60), nullable=True)
    packed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    packed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    dispatched_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    order: Mapped[Order] = relationship(back_populates="shipments")
    items: Mapped[list[ShipmentItem]] = relationship(back_populates="shipment", cascade="all, delete-orphan")
    tracking_events: Mapped[list[ShipmentTrackingEvent]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan"
    )


class ShipmentItem(Base, CreatedAtMixin):
    __tablename__ = "shipment_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_shipment_items_qty"),
        UniqueConstraint("shipment_id", "order_item_id", "lot_id", name="uq_shipment_items_lot"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    shipment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False
    )
    order_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("order_items.id", ondelete="RESTRICT"), nullable=False
    )
    lot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inventory_lots.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    shipment: Mapped[Shipment] = relationship(back_populates="items")


class ShipmentTrackingEvent(Base, CreatedAtMixin):
    __tablename__ = "shipment_tracking_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    shipment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    location: Mapped[str | None] = mapped_column(String(150), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )

    shipment: Mapped[Shipment] = relationship(back_populates="tracking_events")
