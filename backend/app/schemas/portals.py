"""Pydantic schemas for Phase 2B RBAC-scoped Seller, Warehouse, and Admin foundation endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from app.schemas.common import OrmBaseModel


class SellerDocumentSummary(OrmBaseModel):
    id: uuid.UUID
    document_type: str
    original_filename: str
    verification_status: str
    created_at: datetime


class SellerStatusHistorySummary(OrmBaseModel):
    id: uuid.UUID
    from_status: str | None
    to_status: str
    reason: str | None
    created_at: datetime


class SellerOnboardingStatusResponse(OrmBaseModel):
    id: uuid.UUID
    business_name: str
    legal_name: str
    seller_type: str
    onboarding_status: str
    rejection_reason: str | None
    documents: list[SellerDocumentSummary]
    status_history: list[SellerStatusHistorySummary]


class WarehouseSummaryResponse(OrmBaseModel):
    id: uuid.UUID
    code: str
    name: str
    address_line1: str
    city: str
    pincode_id: uuid.UUID
    contact_phone: str | None
    is_active: bool


class WarehouseZoneResponse(OrmBaseModel):
    id: uuid.UUID
    warehouse_id: uuid.UUID
    code: str
    name: str
    zone_type: str
    is_active: bool
