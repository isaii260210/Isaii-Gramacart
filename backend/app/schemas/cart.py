"""Pydantic schemas for server-priced customer shopping cart."""

from __future__ import annotations

import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class CartItemAddRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    listing_id: uuid.UUID
    quantity: int = Field(default=1, ge=1, le=500)


class CartItemUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(..., ge=0, le=500)


class CartItemDetail(BaseModel):
    id: uuid.UUID
    listing_id: uuid.UUID
    variant_id: uuid.UUID
    product_id: uuid.UUID
    product_title: str
    product_slug: str
    variant_label: str
    sku_code: str
    seller_id: uuid.UUID
    seller_name: str
    quantity: int
    min_order_qty: int
    max_order_qty: int
    mrp: Decimal
    unit_price: Decimal
    gst_rate: Decimal
    line_subtotal: Decimal
    line_estimated_gst: Decimal
    available_qty: int
    is_available: bool
    warning: str | None = None


class CartServiceabilitySummary(BaseModel):
    pincode: str
    is_serviceable: bool
    district_name: str
    warehouse_code: str | None = None
    estimated_delivery_days: int | None = None
    estimated_shipping_fee: Decimal | None = None


class CartResponse(BaseModel):
    id: uuid.UUID | None
    items: list[CartItemDetail]
    total_items: int
    total_quantity: int
    subtotal_amount: Decimal
    estimated_tax_amount: Decimal
    estimated_total_amount: Decimal
    warnings: list[str]
    serviceability: CartServiceabilitySummary | None = None
