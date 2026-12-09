"""Pydantic schemas for geography (states, districts, pincodes, serviceability)."""

from __future__ import annotations

import uuid
from decimal import Decimal

from app.schemas.common import OrmBaseModel


class StateResponse(OrmBaseModel):
    id: uuid.UUID
    code: str
    name: str
    gst_state_code: str
    is_launch_active: bool


class DistrictResponse(OrmBaseModel):
    id: uuid.UUID
    state_id: uuid.UUID
    name: str
    code: str | None
    is_active: bool


class ServiceabilityHubSchema(OrmBaseModel):
    warehouse_id: uuid.UUID
    warehouse_code: str
    warehouse_name: str
    warehouse_city: str
    priority: int
    estimated_delivery_days: int
    base_shipping_fee: Decimal


class PincodeLookupResponse(OrmBaseModel):
    id: uuid.UUID
    code: str
    locality_name: str
    is_serviceable: bool
    district: DistrictResponse
    state: StateResponse
    primary_warehouse: ServiceabilityHubSchema | None = None
