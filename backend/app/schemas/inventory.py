"""Pydantic schemas for warehouse inbound ASNs, bin management, inventory balances, and audit ledger."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import OrmBaseModel

InboundFilterStatus = Literal[
    "draft",
    "submitted",
    "in_transit",
    "arrived",
    "inspecting",
    "received_partial",
    "received_complete",
    "cancelled",
]
AdjustmentMovementType = Literal["cycle_count_adjustment", "damage_writeoff"]
TransferMovementKind = Literal["putaway", "bin_transfer"]


class SellerWarehouseHubResponse(OrmBaseModel):
    """Restricted active warehouse hub metadata exposed to approved sellers for ASN creation."""

    id: uuid.UUID
    code: str
    name: str
    city: str


class WarehouseBinResponse(BaseModel):
    id: uuid.UUID
    warehouse_id: uuid.UUID
    zone_id: uuid.UUID
    zone_code: str
    zone_name: str
    zone_type: str
    bin_code: str
    is_pickable: bool
    max_weight_kg: Decimal | None
    is_active: bool


class WarehouseBinCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    zone_id: uuid.UUID
    bin_code: str = Field(..., min_length=2, max_length=40)
    is_pickable: bool = True
    max_weight_kg: Decimal | None = Field(default=None, gt=Decimal("0"))


class SellerInboundItemCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant_id: uuid.UUID
    expected_qty: int = Field(..., ge=1, le=100000)
    seller_batch_code: str | None = Field(default=None, max_length=64)
    expiry_date: date | None = None
    inspection_notes: str | None = Field(default=None, max_length=1000)


class SellerInboundCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    warehouse_id: uuid.UUID
    carrier_name: str | None = Field(default=None, max_length=100)
    tracking_reference: str | None = Field(default=None, max_length=100)
    expected_arrival_date: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    submit_immediately: bool = True
    items: list[SellerInboundItemCreateRequest] = Field(..., min_length=1, max_length=50)


class InboundShipmentItemResponse(BaseModel):
    id: uuid.UUID
    variant_id: uuid.UUID
    sku_code: str
    product_title: str
    variant_label: str
    requires_expiry: bool
    seller_batch_code: str | None
    expiry_date: date | None
    expected_qty: int
    received_good_qty: int
    received_damaged_qty: int
    inspection_notes: str | None


class InboundShipmentResponse(BaseModel):
    id: uuid.UUID
    asn_number: str
    seller_id: uuid.UUID
    seller_business_name: str
    warehouse_id: uuid.UUID
    warehouse_code: str
    warehouse_name: str
    status: str
    carrier_name: str | None
    tracking_reference: str | None
    expected_arrival_date: date | None
    arrived_at: datetime | None
    received_by: uuid.UUID | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    items: list[InboundShipmentItemResponse]


class WarehouseReceiveItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inbound_item_id: uuid.UUID
    received_good_qty: int = Field(..., ge=0, le=100000)
    received_damaged_qty: int = Field(default=0, ge=0, le=100000)
    target_bin_id: uuid.UUID | None = None
    quarantine_bin_id: uuid.UUID | None = None
    lot_number: str | None = Field(default=None, min_length=2, max_length=64)
    manufactured_date: date | None = None
    expiry_date: date | None = None
    inspection_notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_dates(self) -> WarehouseReceiveItemInput:
        if (
            self.manufactured_date is not None
            and self.expiry_date is not None
            and self.expiry_date <= self.manufactured_date
        ):
            raise ValueError("expiry_date must be later than manufactured_date.")
        return self


class WarehouseReceiveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notes: str | None = Field(default=None, max_length=2000)
    items: list[WarehouseReceiveItemInput] = Field(..., min_length=1, max_length=50)


class InventoryBalanceItemResponse(BaseModel):
    id: uuid.UUID
    seller_id: uuid.UUID
    seller_business_name: str
    variant_id: uuid.UUID
    sku_code: str
    product_title: str
    variant_label: str
    warehouse_id: uuid.UUID
    warehouse_code: str
    warehouse_name: str
    warehouse_city: str
    bin_id: uuid.UUID
    bin_code: str
    zone_code: str
    zone_type: str
    is_pickable: bool
    lot_id: uuid.UUID
    lot_number: str
    manufactured_date: date | None
    expiry_date: date | None
    qc_status: str
    qty_on_hand: int
    qty_reserved: int
    available_qty: int
    is_sellable: bool
    updated_at: datetime


class InventoryTotalsSummary(BaseModel):
    total_on_hand: int
    total_reserved: int
    total_available: int
    sellable_available: int


class WarehouseInventoryListResponse(BaseModel):
    warehouse_id: uuid.UUID
    warehouse_code: str
    warehouse_name: str
    summary: InventoryTotalsSummary
    items: list[InventoryBalanceItemResponse]


class SellerInventoryListResponse(BaseModel):
    seller_id: uuid.UUID
    summary: InventoryTotalsSummary
    items: list[InventoryBalanceItemResponse]


class InventoryAdjustRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inventory_balance_id: uuid.UUID
    qty_delta: int = Field(..., ge=-100000, le=100000)
    adjustment_type: AdjustmentMovementType = "cycle_count_adjustment"
    reason: str = Field(..., min_length=3, max_length=500)

    @model_validator(mode="after")
    def validate_delta(self) -> InventoryAdjustRequest:
        if self.qty_delta == 0:
            raise ValueError("qty_delta must be non-zero.")
        if self.adjustment_type == "damage_writeoff" and self.qty_delta > 0:
            raise ValueError("damage_writeoff adjustments must use a negative qty_delta.")
        return self


class InventoryTransferRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_balance_id: uuid.UUID
    destination_bin_id: uuid.UUID
    quantity: int = Field(..., ge=1, le=100000)
    movement_kind: TransferMovementKind = "bin_transfer"
    reason: str | None = Field(default=None, max_length=500)


class InventoryMovementResponse(BaseModel):
    id: uuid.UUID
    inventory_balance_id: uuid.UUID
    seller_id: uuid.UUID
    seller_business_name: str
    variant_id: uuid.UUID
    sku_code: str
    product_title: str
    variant_label: str
    warehouse_id: uuid.UUID
    bin_id: uuid.UUID
    bin_code: str
    lot_id: uuid.UUID
    lot_number: str
    movement_type: str
    qty_on_hand_delta: int
    qty_reserved_delta: int
    balance_on_hand_after: int
    balance_reserved_after: int
    reference_type: str
    reference_id: uuid.UUID
    reason: str | None
    performed_by: uuid.UUID | None
    performed_by_name: str | None
    created_at: datetime
