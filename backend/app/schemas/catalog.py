"""Pydantic schemas for categories, canonical catalog, seller offers, and moderation."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import OrmBaseModel

VALID_UOM_VALUES = {"g", "kg", "ml", "l", "piece", "pack", "set", "meter"}
ModerationDecision = Literal["approved", "rejected", "archived"]
ListingApprovalDecision = Literal["approved", "rejected", "suspended"]


class CategoryResponse(OrmBaseModel):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str
    slug: str
    description: str | None
    default_gst_rate: Decimal
    default_commission_rate: Decimal
    is_active: bool


class CategoryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parent_id: uuid.UUID | None = None
    name: str = Field(..., min_length=2, max_length=120)
    slug: str | None = Field(default=None, min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=2000)
    default_gst_rate: Decimal = Field(default=Decimal("5.00"), ge=Decimal("0.00"), le=Decimal("28.00"))
    default_commission_rate: Decimal = Field(default=Decimal("10.00"), ge=Decimal("0.00"), le=Decimal("50.00"))
    is_active: bool = True


class CategoryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parent_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    default_gst_rate: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("28.00"))
    default_commission_rate: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("50.00"))
    is_active: bool | None = None


class OfferComparisonItem(BaseModel):
    listing_id: uuid.UUID
    seller_id: uuid.UUID
    seller_name: str
    seller_district: str | None
    seller_sku: str | None
    mrp: Decimal
    selling_price: Decimal
    min_order_qty: int
    max_order_qty: int
    available_qty: int
    estimated_delivery_days: int | None = None


class ProductVariantDetailSchema(BaseModel):
    id: uuid.UUID
    sku_code: str
    variant_label: str
    unit_of_measure: str
    net_quantity: Decimal
    gross_weight_grams: int
    barcode_ean: str | None
    variant_attributes: dict[str, Any]
    offers: list[OfferComparisonItem]


class StorefrontProductCard(BaseModel):
    id: uuid.UUID
    title: str
    slug: str
    brand_or_gi_tag: str | None
    category_id: uuid.UUID
    category_name: str
    origin_district_id: uuid.UUID | None
    origin_district_name: str | None
    primary_image_path: str | None
    gst_rate: Decimal
    lowest_price: Decimal | None
    highest_mrp: Decimal | None
    offer_count: int
    variant_count: int
    total_available_qty: int
    average_rating: float | None
    review_count: int
    estimated_delivery_days: int | None = None


class ProductDetailResponse(BaseModel):
    id: uuid.UUID
    category_id: uuid.UUID
    category_name: str
    title: str
    slug: str
    brand_or_gi_tag: str | None
    description: str
    hsn_code: str
    gst_rate: Decimal
    origin_district_id: uuid.UUID | None
    origin_district_name: str | None
    attributes: dict[str, Any]
    primary_image_path: str | None
    gallery_image_paths: list[str]
    average_rating: float | None
    review_count: int
    variants: list[ProductVariantDetailSchema]


class ProductReviewItem(OrmBaseModel):
    id: uuid.UUID
    catalog_product_id: uuid.UUID
    seller_id: uuid.UUID
    rating: int
    title: str | None
    comment: str | None
    created_at: datetime


class VariantProposalInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sku_code: str = Field(..., min_length=3, max_length=64)
    variant_label: str = Field(..., min_length=1, max_length=120)
    unit_of_measure: str
    net_quantity: Decimal = Field(..., gt=Decimal("0"))
    gross_weight_grams: int = Field(..., gt=0)
    barcode_ean: str | None = Field(default=None, max_length=32)
    variant_attributes: dict[str, Any] = Field(default_factory=dict)

    @field_validator("unit_of_measure")
    @classmethod
    def validate_uom(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in VALID_UOM_VALUES:
            raise ValueError(f"unit_of_measure must be one of {sorted(VALID_UOM_VALUES)}.")
        return cleaned


class CatalogProposalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: uuid.UUID
    title: str = Field(..., min_length=3, max_length=250)
    slug: str | None = Field(default=None, min_length=3, max_length=270)
    brand_or_gi_tag: str | None = Field(default=None, max_length=120)
    description: str = Field(..., min_length=10, max_length=5000)
    hsn_code: str = Field(..., pattern=r"^[0-9]{4,8}$")
    gst_rate: Decimal = Field(..., ge=Decimal("0.00"), le=Decimal("28.00"))
    origin_district_id: uuid.UUID | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    primary_image_path: str | None = Field(default=None, max_length=500)
    variants: list[VariantProposalInput] = Field(..., min_length=1, max_length=20)


class SellerCatalogVariantSummary(OrmBaseModel):
    id: uuid.UUID
    sku_code: str
    variant_label: str
    unit_of_measure: str
    net_quantity: Decimal
    gross_weight_grams: int
    is_active: bool


class SellerCatalogProductSummary(BaseModel):
    id: uuid.UUID
    category_id: uuid.UUID
    category_name: str
    title: str
    slug: str
    brand_or_gi_tag: str | None
    description: str
    hsn_code: str
    gst_rate: Decimal
    moderation_status: str
    moderation_notes: str | None
    is_active: bool
    created_at: datetime
    variants: list[SellerCatalogVariantSummary]


class SellerListingCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant_id: uuid.UUID
    seller_sku: str | None = Field(default=None, max_length=64)
    mrp: Decimal = Field(..., gt=Decimal("0"))
    selling_price: Decimal = Field(..., gt=Decimal("0"))
    min_order_qty: int = Field(default=1, ge=1)
    max_order_qty: int = Field(default=50, ge=1)

    @model_validator(mode="after")
    def validate_price_and_qty_bounds(self) -> SellerListingCreateRequest:
        if self.selling_price > self.mrp:
            raise ValueError("selling_price cannot exceed mrp.")
        if self.max_order_qty < self.min_order_qty:
            raise ValueError("max_order_qty cannot be less than min_order_qty.")
        return self


class SellerListingUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seller_sku: str | None = Field(default=None, max_length=64)
    mrp: Decimal | None = Field(default=None, gt=Decimal("0"))
    selling_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    min_order_qty: int | None = Field(default=None, ge=1)
    max_order_qty: int | None = Field(default=None, ge=1)
    is_active: bool | None = None


class SellerListingResponse(BaseModel):
    id: uuid.UUID
    seller_id: uuid.UUID
    seller_business_name: str | None = None
    variant_id: uuid.UUID
    variant_sku_code: str
    variant_label: str
    product_id: uuid.UUID
    product_title: str
    product_slug: str
    seller_sku: str | None
    mrp: Decimal
    selling_price: Decimal
    min_order_qty: int
    max_order_qty: int
    approval_status: str
    is_active: bool
    rejection_reason: str | None
    created_at: datetime


class AdminProductModerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    moderation_status: ModerationDecision
    moderation_notes: str | None = Field(default=None, max_length=2000)


class AdminListingApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_status: ListingApprovalDecision
    rejection_reason: str | None = Field(default=None, max_length=2000)
