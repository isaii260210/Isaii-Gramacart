"""SQLAlchemy repository for categories, shared catalog, listings, reviews, and stock."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.catalog import (
    CatalogProduct,
    Category,
    ProductReview,
    ProductVariant,
    SellerListing,
)
from app.models.geography import District, Pincode
from app.models.sellers import Seller
from app.models.warehouse import InventoryBalance, InventoryLot, Warehouse, WarehouseBin


class CatalogRepository:
    """Data-access layer for public catalog storefront, seller offers, and moderation."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_categories(self, *, active_only: bool = True) -> list[Category]:
        stmt = select(Category)
        if active_only:
            stmt = stmt.where(Category.is_active.is_(True))
        stmt = stmt.order_by(Category.name.asc())
        return list(self.db.scalars(stmt).all())

    def get_category(self, category_id: uuid.UUID) -> Category | None:
        return self.db.get(Category, category_id)

    def get_category_by_slug(self, slug: str) -> Category | None:
        return self.db.scalar(select(Category).where(Category.slug == slug))

    def create_category(self, category: Category) -> Category:
        self.db.add(category)
        self.db.flush()
        return category

    def get_district(self, district_id: uuid.UUID) -> District | None:
        return self.db.get(District, district_id)

    def get_districts_map(self, district_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, District]:
        ids = {d_id for d_id in district_ids if d_id is not None}
        if not ids:
            return {}
        rows = self.db.scalars(select(District).where(District.id.in_(ids))).all()
        return {row.id: row for row in rows}

    def get_pincode_district_names(self, pincode_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, str]:
        ids = {pid for pid in pincode_ids if pid is not None}
        if not ids:
            return {}
        rows = self.db.execute(
            select(Pincode.id, District.name)
            .join(District, District.id == Pincode.district_id)
            .where(Pincode.id.in_(ids))
        ).all()
        return {row.id: row.name for row in rows}

    def list_approved_products(
        self,
        *,
        q: str | None = None,
        category_id: uuid.UUID | None = None,
        district_id: uuid.UUID | None = None,
    ) -> list[CatalogProduct]:
        stmt = (
            select(CatalogProduct)
            .options(
                joinedload(CatalogProduct.category),
                selectinload(CatalogProduct.variants)
                .selectinload(ProductVariant.listings)
                .joinedload(SellerListing.seller),
            )
            .where(
                CatalogProduct.moderation_status == "approved",
                CatalogProduct.is_active.is_(True),
            )
        )
        if category_id is not None:
            stmt = stmt.where(CatalogProduct.category_id == category_id)
        if district_id is not None:
            stmt = stmt.where(CatalogProduct.origin_district_id == district_id)
        if q:
            like = f"%{q.strip()}%"
            variant_match = (
                select(ProductVariant.catalog_product_id)
                .where(
                    ProductVariant.is_active.is_(True),
                    or_(
                        ProductVariant.sku_code.ilike(like),
                        ProductVariant.variant_label.ilike(like),
                    ),
                )
            )
            stmt = stmt.where(
                or_(
                    CatalogProduct.title.ilike(like),
                    CatalogProduct.brand_or_gi_tag.ilike(like),
                    CatalogProduct.description.ilike(like),
                    CatalogProduct.id.in_(variant_match),
                )
            )
        stmt = stmt.order_by(CatalogProduct.created_at.desc(), CatalogProduct.title.asc())
        return list(self.db.scalars(stmt).unique().all())

    def get_approved_product_by_id_or_slug(self, id_or_slug: str) -> CatalogProduct | None:
        base_opts = (
            joinedload(CatalogProduct.category),
            selectinload(CatalogProduct.variants)
            .selectinload(ProductVariant.listings)
            .joinedload(SellerListing.seller),
        )
        filters = [
            CatalogProduct.moderation_status == "approved",
            CatalogProduct.is_active.is_(True),
        ]
        try:
            parsed = uuid.UUID(id_or_slug)
            stmt = select(CatalogProduct).options(*base_opts).where(*filters, CatalogProduct.id == parsed)
        except ValueError:
            stmt = select(CatalogProduct).options(*base_opts).where(*filters, CatalogProduct.slug == id_or_slug)
        return self.db.scalar(stmt)

    def get_available_qty_by_seller_variant(
        self,
        variant_ids: Iterable[uuid.UUID],
        *,
        warehouse_ids: Iterable[uuid.UUID] | None = None,
    ) -> dict[tuple[uuid.UUID, uuid.UUID], int]:
        v_ids = list({vid for vid in variant_ids})
        if not v_ids:
            return {}
        w_ids: list[uuid.UUID] | None = list(warehouse_ids) if warehouse_ids is not None else None
        if w_ids is not None and not w_ids:
            return {}

        stmt = (
            select(
                InventoryBalance.seller_id,
                InventoryBalance.variant_id,
                func.coalesce(
                    func.sum(InventoryBalance.qty_on_hand - InventoryBalance.qty_reserved),
                    0,
                ).label("available_qty"),
            )
            .join(Warehouse, Warehouse.id == InventoryBalance.warehouse_id)
            .join(WarehouseBin, WarehouseBin.id == InventoryBalance.bin_id)
            .join(InventoryLot, InventoryLot.id == InventoryBalance.lot_id)
            .where(
                InventoryBalance.variant_id.in_(v_ids),
                Warehouse.is_active.is_(True),
                WarehouseBin.is_active.is_(True),
                WarehouseBin.is_pickable.is_(True),
                InventoryLot.qc_status == "passed",
                or_(InventoryLot.expiry_date.is_(None), InventoryLot.expiry_date >= date.today()),
            )
            .group_by(InventoryBalance.seller_id, InventoryBalance.variant_id)
        )
        if w_ids is not None:
            stmt = stmt.where(InventoryBalance.warehouse_id.in_(w_ids))

        rows = self.db.execute(stmt).all()
        return {(row.seller_id, row.variant_id): max(0, int(row.available_qty or 0)) for row in rows}

    def get_review_stats_by_product_ids(
        self,
        product_ids: Iterable[uuid.UUID],
    ) -> dict[uuid.UUID, tuple[float | None, int]]:
        p_ids = list({pid for pid in product_ids})
        if not p_ids:
            return {}
        rows = self.db.execute(
            select(
                ProductReview.catalog_product_id,
                func.avg(ProductReview.rating).label("avg_rating"),
                func.count(ProductReview.id).label("cnt"),
            )
            .where(
                ProductReview.catalog_product_id.in_(p_ids),
                ProductReview.is_visible.is_(True),
            )
            .group_by(ProductReview.catalog_product_id)
        ).all()
        result: dict[uuid.UUID, tuple[float | None, int]] = {}
        for row in rows:
            avg_val = round(float(row.avg_rating), 2) if row.avg_rating is not None else None
            result[row.catalog_product_id] = (avg_val, int(row.cnt))
        return result

    def list_product_reviews(
        self,
        product_id: uuid.UUID,
        *,
        page: int,
        page_size: int,
    ) -> tuple[list[ProductReview], int]:
        filters = [
            ProductReview.catalog_product_id == product_id,
            ProductReview.is_visible.is_(True),
        ]
        total = self.db.scalar(select(func.count(ProductReview.id)).where(*filters)) or 0
        items = list(
            self.db.scalars(
                select(ProductReview)
                .where(*filters)
                .order_by(ProductReview.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return items, int(total)

    def search_catalog_for_seller(self, q: str | None) -> list[CatalogProduct]:
        stmt = (
            select(CatalogProduct)
            .options(
                joinedload(CatalogProduct.category),
                selectinload(CatalogProduct.variants),
            )
            .where(
                CatalogProduct.is_active.is_(True),
                CatalogProduct.moderation_status == "approved",
            )
        )
        if q:
            like = f"%{q.strip()}%"
            variant_match = select(ProductVariant.catalog_product_id).where(ProductVariant.sku_code.ilike(like))
            stmt = stmt.where(
                or_(
                    CatalogProduct.title.ilike(like),
                    CatalogProduct.brand_or_gi_tag.ilike(like),
                    CatalogProduct.slug.ilike(like),
                    CatalogProduct.id.in_(variant_match),
                )
            )
        stmt = stmt.order_by(CatalogProduct.title.asc()).limit(50)
        return list(self.db.scalars(stmt).unique().all())

    def get_product_by_id(self, product_id: uuid.UUID) -> CatalogProduct | None:
        return self.db.scalar(
            select(CatalogProduct)
            .options(
                joinedload(CatalogProduct.category),
                selectinload(CatalogProduct.variants),
            )
            .where(CatalogProduct.id == product_id)
        )

    def get_product_by_slug(self, slug: str) -> CatalogProduct | None:
        return self.db.scalar(select(CatalogProduct).where(CatalogProduct.slug == slug))

    def get_existing_skus(self, sku_codes: Iterable[str]) -> set[str]:
        codes = [c for c in sku_codes if c]
        if not codes:
            return set()
        rows = self.db.scalars(select(ProductVariant.sku_code).where(ProductVariant.sku_code.in_(codes))).all()
        return set(rows)

    def create_product(self, product: CatalogProduct) -> CatalogProduct:
        self.db.add(product)
        self.db.flush()
        return product

    def get_variant_with_product(self, variant_id: uuid.UUID) -> ProductVariant | None:
        return self.db.scalar(
            select(ProductVariant)
            .options(joinedload(ProductVariant.product))
            .where(ProductVariant.id == variant_id)
        )

    def get_listing_by_id(self, listing_id: uuid.UUID) -> SellerListing | None:
        return self.db.scalar(
            select(SellerListing)
            .options(
                joinedload(SellerListing.seller),
                joinedload(SellerListing.variant).joinedload(ProductVariant.product),
            )
            .where(SellerListing.id == listing_id)
        )

    def get_listing_by_seller_variant(self, seller_id: uuid.UUID, variant_id: uuid.UUID) -> SellerListing | None:
        return self.db.scalar(
            select(SellerListing).where(
                SellerListing.seller_id == seller_id,
                SellerListing.variant_id == variant_id,
            )
        )

    def list_seller_listings(self, seller_id: uuid.UUID) -> list[SellerListing]:
        stmt = (
            select(SellerListing)
            .options(
                joinedload(SellerListing.seller),
                joinedload(SellerListing.variant).joinedload(ProductVariant.product),
            )
            .where(SellerListing.seller_id == seller_id)
            .order_by(SellerListing.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def create_listing(self, listing: SellerListing) -> SellerListing:
        self.db.add(listing)
        self.db.flush()
        return listing

    def list_pending_products(self) -> list[CatalogProduct]:
        stmt = (
            select(CatalogProduct)
            .options(
                joinedload(CatalogProduct.category),
                selectinload(CatalogProduct.variants),
            )
            .where(CatalogProduct.moderation_status == "pending")
            .order_by(CatalogProduct.created_at.asc())
        )
        return list(self.db.scalars(stmt).unique().all())

    def list_pending_listings(self) -> list[SellerListing]:
        stmt = (
            select(SellerListing)
            .options(
                joinedload(SellerListing.seller),
                joinedload(SellerListing.variant).joinedload(ProductVariant.product),
            )
            .where(SellerListing.approval_status == "pending")
            .order_by(SellerListing.created_at.asc())
        )
        return list(self.db.scalars(stmt).all())
