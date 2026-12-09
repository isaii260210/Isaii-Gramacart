"""Pydantic schemas for transactional checkout, simulated payments, customer orders, and warehouse fulfilment."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

PaymentProviderInput = Literal["upi_mock", "cod"]
PaymentOutcomeInput = Literal["succeeded", "failed"]


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    address_id: uuid.UUID
    payment_provider: PaymentProviderInput = "upi_mock"


class PaymentSummaryResponse(BaseModel):
    id: uuid.UUID
    payment_provider: str
    provider_order_id: str | None
    provider_payment_id: str | None
    amount: Decimal
    currency: str
    payment_method: str | None
    status: str
    failure_reason: str | None
    paid_at: datetime | None


class CheckoutResponse(BaseModel):
    order_id: uuid.UUID
    order_number: str
    status: str
    payment_status: str
    subtotal_amount: Decimal
    tax_amount: Decimal
    shipping_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    currency: str
    reservation_expires_at: datetime | None
    payment: PaymentSummaryResponse


class PaymentConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: PaymentOutcomeInput = "succeeded"
    payment_method: str | None = Field(default="upi", max_length=40)
    provider_payment_id: str | None = Field(default=None, max_length=128)
    failure_reason: str | None = Field(default=None, max_length=500)


class OrderCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=500)


class OrderItemResponse(BaseModel):
    id: uuid.UUID
    listing_id: uuid.UUID
    variant_id: uuid.UUID
    seller_id: uuid.UUID
    product_title_snapshot: str
    variant_label_snapshot: str
    sku_snapshot: str
    seller_name_snapshot: str
    quantity: int
    unit_mrp_snapshot: Decimal
    unit_price_snapshot: Decimal
    gst_rate_snapshot: Decimal
    tax_amount: Decimal
    line_total: Decimal
    fulfilment_status: str


class OrderStatusHistoryResponse(BaseModel):
    id: uuid.UUID
    from_status: str | None
    to_status: str
    notes: str | None
    created_at: datetime


class ShipmentTrackingEventResponse(BaseModel):
    id: uuid.UUID
    status: str
    location: str | None
    description: str
    event_time: datetime


class ShipmentItemResponse(BaseModel):
    id: uuid.UUID
    order_item_id: uuid.UUID
    sku_code: str
    product_title: str
    variant_label: str
    lot_id: uuid.UUID
    lot_number: str
    quantity: int


class CustomerShipmentSummaryResponse(BaseModel):
    id: uuid.UUID
    shipment_number: str
    warehouse_id: uuid.UUID
    warehouse_code: str
    warehouse_name: str
    status: str
    carrier_name: str | None
    awb_tracking_number: str | None
    packed_at: datetime | None
    dispatched_at: datetime | None
    delivered_at: datetime | None
    items: list[ShipmentItemResponse]
    tracking_events: list[ShipmentTrackingEventResponse]


class OrderSummaryResponse(BaseModel):
    id: uuid.UUID
    order_number: str
    status: str
    payment_status: str
    subtotal_amount: Decimal
    tax_amount: Decimal
    shipping_amount: Decimal
    total_amount: Decimal
    currency: str
    item_count: int
    total_quantity: int
    placed_at: datetime | None
    created_at: datetime


class OrderDetailResponse(BaseModel):
    id: uuid.UUID
    order_number: str
    customer_id: uuid.UUID
    status: str
    payment_status: str
    subtotal_amount: Decimal
    tax_amount: Decimal
    shipping_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    currency: str
    shipping_address_snapshot: dict[str, Any]
    placed_at: datetime | None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    reservation_expires_at: datetime | None
    created_at: datetime
    payment: PaymentSummaryResponse | None
    items: list[OrderItemResponse]
    shipments: list[CustomerShipmentSummaryResponse]
    status_history: list[OrderStatusHistoryResponse]


# ------------------------------------------------------------------
# Warehouse Order Fulfilment Schemas (Pick -> Pack -> Dispatch)
# ------------------------------------------------------------------


class PickTaskItemResponse(BaseModel):
    id: uuid.UUID
    order_item_id: uuid.UUID
    stock_reservation_id: uuid.UUID
    sku_code: str
    product_title: str
    variant_label: str
    bin_id: uuid.UUID
    bin_code: str
    lot_id: uuid.UUID
    lot_number: str
    qty_to_pick: int
    qty_picked: int
    status: str
    picked_at: datetime | None


class PickTaskResponse(BaseModel):
    id: uuid.UUID
    task_number: str
    order_id: uuid.UUID
    order_number: str
    order_status: str
    warehouse_id: uuid.UUID
    assigned_to: uuid.UUID | None
    assigned_to_name: str | None
    status: str
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    items: list[PickTaskItemResponse]


class CompletePickItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pick_task_item_id: uuid.UUID
    qty_picked: int = Field(..., ge=1, le=100000)


class CompletePickRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[CompletePickItemInput] | None = Field(default=None, min_length=1, max_length=100)


class WarehouseShipmentResponse(BaseModel):
    id: uuid.UUID
    shipment_number: str
    order_id: uuid.UUID
    order_number: str
    order_status: str
    warehouse_id: uuid.UUID
    pick_task_id: uuid.UUID | None
    status: str
    recipient_name: str | None
    delivery_city: str | None
    delivery_pincode: str | None
    carrier_name: str | None
    awb_tracking_number: str | None
    package_weight_grams: int | None
    package_dimensions_cm: str | None
    packed_at: datetime | None
    dispatched_at: datetime | None
    created_at: datetime
    items: list[ShipmentItemResponse]
    tracking_events: list[ShipmentTrackingEventResponse]


class PackShipmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    package_weight_grams: int = Field(..., gt=0, le=500000)
    package_dimensions_cm: str | None = Field(default=None, min_length=3, max_length=60)


class DispatchShipmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    carrier_name: str = Field(..., min_length=2, max_length=100)
    awb_tracking_number: str = Field(..., min_length=3, max_length=100)


class WarehouseOrderSummaryResponse(BaseModel):
    order_id: uuid.UUID
    order_number: str
    order_status: str
    payment_status: str
    recipient_name: str | None
    delivery_city: str | None
    delivery_pincode: str | None
    placed_at: datetime | None
    pick_task_id: uuid.UUID
    pick_task_number: str
    pick_status: str
    assigned_to_name: str | None
    total_qty_to_pick: int
    total_qty_picked: int
    shipment_id: uuid.UUID | None
    shipment_number: str | None
    shipment_status: str | None
    awb_tracking_number: str | None
