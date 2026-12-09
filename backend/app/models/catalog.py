"""Shared catalog, variants, seller listings, reviews, and commission rules models."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONBType, TimestampMixin, default_uuid

if TYPE_CHECKING:
    from app.models.sellers import Seller


class Category(Base, TimestampMixin):
    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint("default_gst_rate >= 0 AND default_gst_rate <= 28", name="chk_categories_gst"),
        CheckConstraint("default_commission_rate >= 0 AND default_commission_rate <= 50", name="chk_categories_commission"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(140), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("5.00"))
    default_commission_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("10.00"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    products: Mapped[list[CatalogProduct]] = relationship(back_populates="category")


class CatalogProduct(Base, TimestampMixin):
    __tablename__ = "catalog_products"
    __table_args__ = (
        CheckConstraint("gst_rate >= 0 AND gst_rate <= 28", name="chk_catalog_products_gst"),
        CheckConstraint(
            "moderation_status IN ('pending', 'approved', 'rejected', 'archived')",
            name="chk_catalog_products_moderation",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    slug: Mapped[str] = mapped_column(String(270), nullable=False, unique=True)
    brand_or_gi_tag: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    hsn_code: Mapped[str] = mapped_column(String(8), nullable=False)
    gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    origin_district_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("districts.id", ondelete="SET NULL"), nullable=True
    )
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    primary_image_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    gallery_image_paths: Mapped[list[str]] = mapped_column(JSONBType, nullable=False, default=list)
    moderation_status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    moderation_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    category: Mapped[Category] = relationship(back_populates="products")
    variants: Mapped[list[ProductVariant]] = relationship(back_populates="product", cascade="all, delete-orphan")


class ProductVariant(Base, TimestampMixin):
    __tablename__ = "product_variants"
    __table_args__ = (
        CheckConstraint(
            "unit_of_measure IN ('g', 'kg', 'ml', 'l', 'piece', 'pack', 'set', 'meter')",
            name="chk_product_variants_uom",
        ),
        CheckConstraint("net_quantity > 0", name="chk_product_variants_net_qty"),
        CheckConstraint("gross_weight_grams > 0", name="chk_product_variants_weight"),
        UniqueConstraint("catalog_product_id", "variant_label", name="uq_product_variants_label"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    catalog_product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("catalog_products.id", ondelete="CASCADE"), nullable=False
    )
    sku_code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    variant_label: Mapped[str] = mapped_column(String(120), nullable=False)
    unit_of_measure: Mapped[str] = mapped_column(String(20), nullable=False)
    net_quantity: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    gross_weight_grams: Mapped[int] = mapped_column(Integer, nullable=False)
    barcode_ean: Mapped[str | None] = mapped_column(String(32), nullable=True)
    variant_attributes: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    product: Mapped[CatalogProduct] = relationship(back_populates="variants")
    listings: Mapped[list[SellerListing]] = relationship(back_populates="variant")


class SellerListing(Base, TimestampMixin):
    __tablename__ = "seller_listings"
    __table_args__ = (
        CheckConstraint("mrp > 0", name="chk_seller_listings_mrp"),
        CheckConstraint("selling_price > 0 AND selling_price <= mrp", name="chk_seller_listings_price"),
        CheckConstraint("min_order_qty >= 1", name="chk_seller_listings_min_qty"),
        CheckConstraint("max_order_qty >= min_order_qty", name="chk_seller_listings_max_qty"),
        CheckConstraint(
            "approval_status IN ('pending', 'approved', 'rejected', 'suspended')",
            name="chk_seller_listings_status",
        ),
        UniqueConstraint("seller_id", "variant_id", name="uq_seller_listings_seller_variant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False
    )
    seller_sku: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mrp: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    min_order_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    max_order_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    approval_status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    seller: Mapped[Seller] = relationship(back_populates="listings")
    variant: Mapped[ProductVariant] = relationship(back_populates="listings")


class CommissionRule(Base, TimestampMixin):
    __tablename__ = "commission_rules"
    __table_args__ = (
        CheckConstraint("commission_rate >= 0 AND commission_rate <= 50", name="chk_commission_rules_rate"),
        CheckConstraint("effective_to IS NULL OR effective_to > effective_from", name="chk_commission_rules_window"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("categories.id", ondelete="CASCADE"), nullable=True
    )
    seller_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=True
    )
    commission_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True
    )


class ProductReview(Base, TimestampMixin):
    __tablename__ = "product_reviews"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="chk_product_reviews_rating"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    catalog_product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("catalog_products.id", ondelete="CASCADE"), nullable=False
    )
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    order_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("order_items.id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    title: Mapped[str | None] = mapped_column(String(150), nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
