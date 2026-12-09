"""Payments, webhooks, returns, refunds, and seller settlements SQLAlchemy models."""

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


class Payment(Base, TimestampMixin):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("payment_provider IN ('razorpay', 'stripe', 'upi_mock', 'cod')", name="chk_payments_provider"),
        CheckConstraint("amount > 0", name="chk_payments_amount"),
        CheckConstraint("status IN ('initiated', 'pending', 'captured', 'failed', 'refunded')", name="chk_payments_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False
    )
    payment_provider: Mapped[str] = mapped_column(String(40), nullable=False)
    provider_order_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    provider_payment_id: Mapped[str | None] = mapped_column(String(128), nullable=True, unique=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="INR")
    payment_method: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="initiated")
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PaymentWebhookEvent(Base, CreatedAtMixin):
    __tablename__ = "payment_webhook_events"
    __table_args__ = (
        UniqueConstraint("provider", "provider_event_id", name="uq_webhook_provider_event"),
        CheckConstraint("processing_status IN ('received', 'processed', 'ignored', 'failed')", name="chk_webhook_processing_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    provider_event_id: Mapped[str] = mapped_column(String(150), nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    processing_status: Mapped[str] = mapped_column(String(25), nullable=False, default="received")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ReturnRequest(Base, TimestampMixin):
    __tablename__ = "return_requests"
    __table_args__ = (
        CheckConstraint(
            "reason_category IN ('damaged', 'expired', 'wrong_item', 'quality_issue', 'missing_parts', 'other')",
            name="chk_return_requests_reason",
        ),
        CheckConstraint(
            "status IN ('requested', 'approved', 'rejected', 'pickup_scheduled', "
            "'received_at_warehouse', 'inspected', 'refunded', 'closed')",
            name="chk_return_requests_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    return_number: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    reason_category: Mapped[str] = mapped_column(String(40), nullable=False)
    customer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_image_paths: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="requested")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    items: Mapped[list[ReturnItem]] = relationship(back_populates="return_request", cascade="all, delete-orphan")


class ReturnItem(Base, TimestampMixin):
    __tablename__ = "return_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_return_items_qty"),
        CheckConstraint(
            "inspection_outcome IS NULL OR inspection_outcome IN ('pending', 'restockable', 'damaged_writeoff', 'return_to_seller')",
            name="chk_return_items_outcome",
        ),
        CheckConstraint("refund_amount >= 0", name="chk_return_items_refund"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    return_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("return_requests.id", ondelete="CASCADE"), nullable=False
    )
    order_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("order_items.id", ondelete="RESTRICT"), nullable=False
    )
    shipment_item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("shipment_items.id", ondelete="RESTRICT"), nullable=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    inspection_outcome: Mapped[str | None] = mapped_column(String(30), nullable=True)
    restocked_lot_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inventory_lots.id", ondelete="SET NULL"), nullable=True
    )
    refund_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    return_request: Mapped[ReturnRequest] = relationship(back_populates="items")


class Refund(Base, TimestampMixin):
    __tablename__ = "refunds"
    __table_args__ = (
        CheckConstraint("amount > 0", name="chk_refunds_amount"),
        CheckConstraint("status IN ('initiated', 'processing', 'succeeded', 'failed')", name="chk_refunds_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    return_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("return_requests.id", ondelete="RESTRICT"), nullable=True
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False
    )
    payment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("payments.id", ondelete="RESTRICT"), nullable=False
    )
    provider_refund_id: Mapped[str | None] = mapped_column(String(128), nullable=True, unique=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="initiated")
    processed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SellerLedgerEntry(Base, CreatedAtMixin):
    __tablename__ = "seller_ledger_entries"
    __table_args__ = (
        CheckConstraint(
            "entry_type IN ('sale_credit', 'commission_debit', 'return_clawback', "
            "'commission_reversal', 'shipping_recovery', 'payout_debit', 'manual_adjustment')",
            name="chk_seller_ledger_type",
        ),
        CheckConstraint("amount <> 0", name="chk_seller_ledger_amount_nonzero"),
        CheckConstraint("eligibility_status IN ('held', 'eligible', 'settled', 'reversed')", name="chk_seller_ledger_eligibility"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="RESTRICT"), nullable=False
    )
    order_item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("order_items.id", ondelete="RESTRICT"), nullable=True
    )
    return_item_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("return_items.id", ondelete="RESTRICT"), nullable=True
    )
    entry_type: Mapped[str] = mapped_column(String(30), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    eligibility_status: Mapped[str] = mapped_column(String(25), nullable=False, default="held")
    eligible_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)


class SellerPayout(Base, TimestampMixin):
    __tablename__ = "seller_payouts"
    __table_args__ = (
        CheckConstraint("gross_sales_amount >= 0", name="chk_seller_payouts_gross"),
        CheckConstraint("commission_deducted >= 0", name="chk_seller_payouts_comm"),
        CheckConstraint("net_payout_amount > 0", name="chk_seller_payouts_net"),
        CheckConstraint("status IN ('pending', 'processing', 'completed', 'failed')", name="chk_seller_payouts_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    payout_reference: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="RESTRICT"), nullable=False
    )
    gross_sales_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    commission_deducted: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    adjustments_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    net_payout_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="pending")
    bank_utr_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    initiated_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    items: Mapped[list[SellerPayoutItem]] = relationship(back_populates="payout", cascade="all, delete-orphan")


class SellerPayoutItem(Base, CreatedAtMixin):
    __tablename__ = "seller_payout_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    payout_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("seller_payouts.id", ondelete="CASCADE"), nullable=False
    )
    ledger_entry_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("seller_ledger_entries.id", ondelete="RESTRICT"), nullable=False, unique=True
    )

    payout: Mapped[SellerPayout] = relationship(back_populates="items")
