"""Service layer for categories, canonical catalog storefront, seller offers, and admin moderation."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.core.exceptions import AppException
from app.models.catalog import CatalogProduct, Category, ProductVariant, SellerListing
from app.repositories.catalog_repository import CatalogRepository
from app.repositories.geography_repository import GeographyRepository
from app.schemas.catalog import (
    AdminListingApprovalRequest,
    AdminProductModerationRequest,
    CatalogProposalRequest,
    CategoryCreateRequest,
    CategoryResponse,
    CategoryUpdateRequest,
    OfferComparisonItem,
    ProductDetailResponse,
    ProductReviewItem,
    ProductVariantDetailSchema,
    SellerCatalogProductSummary,
    SellerCatalogVariantSummary,
    SellerListingCreateRequest,
    SellerListingResponse,
    SellerListingUpdateRequest,
    StorefrontProductCard,
)
from app.schemas.common import PaginatedResponse
from app.services.geography_service import INDIAN_PINCODE_RE

SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")


def _slugify(raw: str) -> str:
    slug = SLUG_CLEAN_RE.sub("-", raw.strip().lower()).strip("-")
    return slug or f"item-{uuid.uuid4().hex[:8]}"


class CatalogService:
    """Handles public catalog search, offer comparison, seller proposals/listings, and admin moderation."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CatalogRepository(db)
        self.geography = GeographyRepository(db)

    def _resolve_pincode_scope(
        self,
        pincode_code: str | None,
    ) -> tuple[list[uuid.UUID] | None, int | None]:
        """Resolve serviceable warehouse IDs and primary ETA days for an optional 6-digit pincode."""
        if not pincode_code:
            return None, None
        cleaned = pincode_code.strip()
        if not INDIAN_PINCODE_RE.match(cleaned):
            raise AppException(
                422,
                "INVALID_PINCODE_FORMAT",
                "PIN code must be a valid 6-digit Indian postal code (cannot start with 0).",
            )
        pincode = self.geography.get_pincode_by_code(cleaned)
        if pincode is None:
            raise AppException(404, "PINCODE_NOT_FOUND", f"PIN code {cleaned} is not registered.")
        if not pincode.is_serviceable:
            return [], None
        entries = self.geography.list_serviceable_entries(pincode.district_id)
        if not entries:
            return [], None
        return [e.warehouse_id for e in entries], entries[0].estimated_delivery_days

    def list_public_categories(self) -> list[CategoryResponse]:
        return [CategoryResponse.model_validate(c) for c in self.repo.list_categories(active_only=True)]

    def list_products(
        self,
        *,
        q: str | None,
        category_id: uuid.UUID | None,
        district_id: uuid.UUID | None,
        min_price: Decimal | None,
        max_price: Decimal | None,
        in_stock_only: bool,
        pincode: str | None,
        sort: str,
        page: int,
        page_size: int,
    ) -> PaginatedResponse[StorefrontProductCard]:
        if min_price is not None and max_price is not None and min_price > max_price:
            raise AppException(422, "INVALID_PRICE_RANGE", "min_price cannot exceed max_price.")

        warehouse_ids, eta_days = self._resolve_pincode_scope(pincode)
        products = self.repo.list_approved_products(q=q, category_id=category_id, district_id=district_id)

        all_variant_ids = [
            v.id for p in products for v in p.variants if v.is_active
        ]
        stock_map = self.repo.get_available_qty_by_seller_variant(
            all_variant_ids, warehouse_ids=warehouse_ids
        )
        review_stats = self.repo.get_review_stats_by_product_ids([p.id for p in products])
        districts_map = self.repo.get_districts_map(
            [p.origin_district_id for p in products if p.origin_district_id is not None]
        )

        cards: list[StorefrontProductCard] = []
        for product in products:
            active_variants = [v for v in product.variants if v.is_active]
            active_offers: list[tuple[SellerListing, int]] = []
            for variant in active_variants:
                for listing in variant.listings:
                    if (
                        listing.approval_status == "approved"
                        and listing.is_active
                        and listing.seller.onboarding_status == "approved"
                    ):
                        qty = stock_map.get((listing.seller_id, variant.id), 0)
                        active_offers.append((listing, qty))

            lowest_price = min((o.selling_price for o, _ in active_offers), default=None)
            highest_mrp = max((o.mrp for o, _ in active_offers), default=None)
            total_qty = sum(qty for _, qty in active_offers)

            if min_price is not None and (lowest_price is None or lowest_price < min_price):
                continue
            if max_price is not None and (lowest_price is None or lowest_price > max_price):
                continue
            if in_stock_only and total_qty <= 0:
                continue

            avg_rating, rev_count = review_stats.get(product.id, (None, 0))
            dist = districts_map.get(product.origin_district_id) if product.origin_district_id else None

            cards.append(
                StorefrontProductCard(
                    id=product.id,
                    title=product.title,
                    slug=product.slug,
                    brand_or_gi_tag=product.brand_or_gi_tag,
                    category_id=product.category_id,
                    category_name=product.category.name,
                    origin_district_id=product.origin_district_id,
                    origin_district_name=dist.name if dist else None,
                    primary_image_path=product.primary_image_path,
                    gst_rate=product.gst_rate,
                    lowest_price=lowest_price,
                    highest_mrp=highest_mrp,
                    offer_count=len(active_offers),
                    variant_count=len(active_variants),
                    total_available_qty=total_qty,
                    average_rating=avg_rating,
                    review_count=rev_count,
                    estimated_delivery_days=eta_days if active_offers else None,
                )
            )

        if sort == "price_asc":
            cards.sort(key=lambda c: (c.lowest_price is None, c.lowest_price or Decimal("0"), c.title))
        elif sort == "price_desc":
            cards.sort(key=lambda c: (c.lowest_price is None, -(c.lowest_price or Decimal("0")), c.title))
        elif sort == "rating":
            cards.sort(key=lambda c: (-(c.average_rating or 0.0), -c.review_count, c.title))
        else:
            q_lower = q.strip().lower() if q else ""
            cards.sort(
                key=lambda c: (
                    0 if (q_lower and c.title.lower().startswith(q_lower)) else 1,
                    0 if c.total_available_qty > 0 else 1,
                    -c.offer_count,
                    c.title,
                )
            )

        total = len(cards)
        start = (page - 1) * page_size
        return PaginatedResponse.create(
            items=cards[start : start + page_size],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_product_detail(
        self,
        id_or_slug: str,
        *,
        pincode: str | None = None,
    ) -> ProductDetailResponse:
        warehouse_ids, eta_days = self._resolve_pincode_scope(pincode)
        product = self.repo.get_approved_product_by_id_or_slug(id_or_slug)
        if product is None:
            raise AppException(404, "PRODUCT_NOT_FOUND", "Catalog product not found.")

        active_variants = sorted(
            [v for v in product.variants if v.is_active],
            key=lambda v: (v.net_quantity, v.variant_label),
        )
        stock_map = self.repo.get_available_qty_by_seller_variant(
            [v.id for v in active_variants], warehouse_ids=warehouse_ids
        )
        review_stats = self.repo.get_review_stats_by_product_ids([product.id])
        avg_rating, rev_count = review_stats.get(product.id, (None, 0))
        dist = self.repo.get_district(product.origin_district_id) if product.origin_district_id else None
        seller_pincode_districts = self.repo.get_pincode_district_names(
            listing.seller.origin_pincode_id
            for variant in active_variants
            for listing in variant.listings
        )

        variant_schemas: list[ProductVariantDetailSchema] = []
        for variant in active_variants:
            valid_listings = [
                listing
                for listing in variant.listings
                if (
                    listing.approval_status == "approved"
                    and listing.is_active
                    and listing.seller.onboarding_status == "approved"
                )
            ]
            valid_listings.sort(key=lambda l: (l.selling_price, l.seller.business_name))

            offers = [
                OfferComparisonItem(
                    listing_id=listing.id,
                    seller_id=listing.seller_id,
                    seller_name=listing.seller.business_name,
                    seller_district=seller_pincode_districts.get(listing.seller.origin_pincode_id),
                    seller_sku=listing.seller_sku,
                    mrp=listing.mrp,
                    selling_price=listing.selling_price,
                    min_order_qty=listing.min_order_qty,
                    max_order_qty=listing.max_order_qty,
                    available_qty=stock_map.get((listing.seller_id, variant.id), 0),
                    estimated_delivery_days=eta_days,
                )
                for listing in valid_listings
            ]

            variant_schemas.append(
                ProductVariantDetailSchema(
                    id=variant.id,
                    sku_code=variant.sku_code,
                    variant_label=variant.variant_label,
                    unit_of_measure=variant.unit_of_measure,
                    net_quantity=variant.net_quantity,
                    gross_weight_grams=variant.gross_weight_grams,
                    barcode_ean=variant.barcode_ean,
                    variant_attributes=variant.variant_attributes or {},
                    offers=offers,
                )
            )

        return ProductDetailResponse(
            id=product.id,
            category_id=product.category_id,
            category_name=product.category.name,
            title=product.title,
            slug=product.slug,
            brand_or_gi_tag=product.brand_or_gi_tag,
            description=product.description,
            hsn_code=product.hsn_code,
            gst_rate=product.gst_rate,
            origin_district_id=product.origin_district_id,
            origin_district_name=dist.name if dist else None,
            attributes=product.attributes or {},
            primary_image_path=product.primary_image_path,
            gallery_image_paths=list(product.gallery_image_paths or []),
            average_rating=avg_rating,
            review_count=rev_count,
            variants=variant_schemas,
        )

    def list_product_reviews(
        self,
        product_id: uuid.UUID,
        *,
        page: int,
        page_size: int,
    ) -> PaginatedResponse[ProductReviewItem]:
        product = self.repo.get_product_by_id(product_id)
        if product is None or product.moderation_status != "approved" or not product.is_active:
            raise AppException(404, "PRODUCT_NOT_FOUND", "Catalog product not found.")
        rows, total = self.repo.list_product_reviews(product_id, page=page, page_size=page_size)
        return PaginatedResponse.create(
            items=[ProductReviewItem.model_validate(r) for r in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    # -------------------------------------------------------------------------
    # Seller Catalog Search, Product Proposals & Listings
    # -------------------------------------------------------------------------

    def _to_seller_product_summary(self, product: CatalogProduct) -> SellerCatalogProductSummary:
        return SellerCatalogProductSummary(
            id=product.id,
            category_id=product.category_id,
            category_name=product.category.name,
            title=product.title,
            slug=product.slug,
            brand_or_gi_tag=product.brand_or_gi_tag,
            description=product.description,
            hsn_code=product.hsn_code,
            gst_rate=product.gst_rate,
            moderation_status=product.moderation_status,
            moderation_notes=product.moderation_notes,
            is_active=product.is_active,
            created_at=product.created_at,
            variants=[
                SellerCatalogVariantSummary.model_validate(v)
                for v in sorted(product.variants, key=lambda var: var.variant_label)
            ],
        )

    def _to_seller_listing_response(self, listing: SellerListing) -> SellerListingResponse:
        return SellerListingResponse(
            id=listing.id,
            seller_id=listing.seller_id,
            seller_business_name=listing.seller.business_name if listing.seller else None,
            variant_id=listing.variant_id,
            variant_sku_code=listing.variant.sku_code,
            variant_label=listing.variant.variant_label,
            product_id=listing.variant.catalog_product_id,
            product_title=listing.variant.product.title,
            product_slug=listing.variant.product.slug,
            seller_sku=listing.seller_sku,
            mrp=listing.mrp,
            selling_price=listing.selling_price,
            min_order_qty=listing.min_order_qty,
            max_order_qty=listing.max_order_qty,
            approval_status=listing.approval_status,
            is_active=listing.is_active,
            rejection_reason=listing.rejection_reason,
            created_at=listing.created_at,
        )

    def search_shared_catalog_for_seller(self, q: str | None) -> list[SellerCatalogProductSummary]:
        rows = self.repo.search_catalog_for_seller(q)
        return [self._to_seller_product_summary(p) for p in rows]

    def propose_catalog_product(
        self,
        ctx: AuthContext,
        payload: CatalogProposalRequest,
    ) -> SellerCatalogProductSummary:
        category = self.repo.get_category(payload.category_id)
        if category is None or not category.is_active:
            raise AppException(404, "CATEGORY_NOT_FOUND", "Selected category does not exist or is inactive.")

        if payload.origin_district_id is not None and self.repo.get_district(payload.origin_district_id) is None:
            raise AppException(404, "DISTRICT_NOT_FOUND", "Selected origin district was not found.")

        if payload.slug:
            slug = _slugify(payload.slug)
            if self.repo.get_product_by_slug(slug) is not None:
                raise AppException(409, "PRODUCT_SLUG_EXISTS", f"Product slug '{slug}' is already in use.")
        else:
            base_slug = _slugify(payload.title)[:240]
            slug = base_slug
            if self.repo.get_product_by_slug(slug) is not None:
                slug = f"{base_slug}-{uuid.uuid4().hex[:6]}"

        sku_codes = [v.sku_code.strip().upper() for v in payload.variants]
        if len(sku_codes) != len(set(sku_codes)):
            raise AppException(422, "DUPLICATE_VARIANT_SKU", "Variant SKU codes in one proposal must be unique.")
        labels = [v.variant_label.strip().lower() for v in payload.variants]
        if len(labels) != len(set(labels)):
            raise AppException(422, "DUPLICATE_VARIANT_LABEL", "Variant labels in one product must be unique.")
        existing_skus = self.repo.get_existing_skus(sku_codes)
        if existing_skus:
            raise AppException(
                409,
                "SKU_ALREADY_EXISTS",
                f"Variant SKU code(s) already registered: {', '.join(sorted(existing_skus))}.",
            )

        product = CatalogProduct(
            category_id=category.id,
            title=payload.title.strip(),
            slug=slug,
            brand_or_gi_tag=payload.brand_or_gi_tag.strip() if payload.brand_or_gi_tag else None,
            description=payload.description.strip(),
            hsn_code=payload.hsn_code.strip(),
            gst_rate=payload.gst_rate,
            origin_district_id=payload.origin_district_id,
            attributes=payload.attributes,
            primary_image_path=payload.primary_image_path,
            moderation_status="pending",
            created_by=ctx.profile.id,
            is_active=True,
        )
        for v in payload.variants:
            product.variants.append(
                ProductVariant(
                    sku_code=v.sku_code.strip().upper(),
                    variant_label=v.variant_label.strip(),
                    unit_of_measure=v.unit_of_measure,
                    net_quantity=v.net_quantity,
                    gross_weight_grams=v.gross_weight_grams,
                    barcode_ean=v.barcode_ean.strip() if v.barcode_ean else None,
                    variant_attributes=v.variant_attributes,
                    is_active=True,
                )
            )

        self.repo.create_product(product)
        self.db.commit()
        loaded = self.repo.get_product_by_id(product.id)
        assert loaded is not None
        return self._to_seller_product_summary(loaded)

    def list_my_listings(self, ctx: AuthContext) -> list[SellerListingResponse]:
        assert ctx.seller_id is not None
        return [self._to_seller_listing_response(l) for l in self.repo.list_seller_listings(ctx.seller_id)]

    def create_seller_listing(
        self,
        ctx: AuthContext,
        payload: SellerListingCreateRequest,
    ) -> SellerListingResponse:
        assert ctx.seller_id is not None
        variant = self.repo.get_variant_with_product(payload.variant_id)
        if variant is None or not variant.is_active:
            raise AppException(404, "VARIANT_NOT_FOUND", "Product variant not found or inactive.")
        if variant.product.moderation_status != "approved" or not variant.product.is_active:
            raise AppException(
                400,
                "PRODUCT_NOT_APPROVED",
                "Offers can only be created on approved active catalog products.",
            )
        if self.repo.get_listing_by_seller_variant(ctx.seller_id, variant.id) is not None:
            raise AppException(
                409,
                "LISTING_ALREADY_EXISTS",
                "You already have a seller offer for this product variant. Update the existing listing instead.",
            )

        listing = SellerListing(
            seller_id=ctx.seller_id,
            variant_id=variant.id,
            seller_sku=payload.seller_sku.strip() if payload.seller_sku else None,
            mrp=payload.mrp,
            selling_price=payload.selling_price,
            min_order_qty=payload.min_order_qty,
            max_order_qty=payload.max_order_qty,
            approval_status="pending",
            is_active=True,
        )
        self.repo.create_listing(listing)
        self.db.commit()
        loaded = self.repo.get_listing_by_id(listing.id)
        assert loaded is not None
        return self._to_seller_listing_response(loaded)

    def update_seller_listing(
        self,
        ctx: AuthContext,
        listing_id: uuid.UUID,
        payload: SellerListingUpdateRequest,
    ) -> SellerListingResponse:
        assert ctx.seller_id is not None
        listing = self.repo.get_listing_by_id(listing_id)
        if listing is None:
            raise AppException(404, "LISTING_NOT_FOUND", "Seller listing not found.")
        if listing.seller_id != ctx.seller_id:
            raise AppException(403, "LISTING_ACCESS_DENIED", "You can only update your own seller listings.")

        new_mrp = payload.mrp if payload.mrp is not None else listing.mrp
        new_price = payload.selling_price if payload.selling_price is not None else listing.selling_price
        new_min = payload.min_order_qty if payload.min_order_qty is not None else listing.min_order_qty
        new_max = payload.max_order_qty if payload.max_order_qty is not None else listing.max_order_qty

        if new_price > new_mrp:
            raise AppException(422, "INVALID_LISTING_PRICE", "selling_price cannot exceed mrp.")
        if new_max < new_min:
            raise AppException(422, "INVALID_ORDER_LIMITS", "max_order_qty cannot be less than min_order_qty.")

        if payload.seller_sku is not None:
            listing.seller_sku = payload.seller_sku.strip() or None
        listing.mrp = new_mrp
        listing.selling_price = new_price
        listing.min_order_qty = new_min
        listing.max_order_qty = new_max
        if payload.is_active is not None:
            listing.is_active = payload.is_active

        self.db.commit()
        loaded = self.repo.get_listing_by_id(listing.id)
        assert loaded is not None
        return self._to_seller_listing_response(loaded)

    # -------------------------------------------------------------------------
    # Admin Category & Catalog/Listing Moderation
    # -------------------------------------------------------------------------

    def list_admin_categories(self) -> list[CategoryResponse]:
        return [CategoryResponse.model_validate(c) for c in self.repo.list_categories(active_only=False)]

    def create_admin_category(self, payload: CategoryCreateRequest) -> CategoryResponse:
        if payload.parent_id is not None and self.repo.get_category(payload.parent_id) is None:
            raise AppException(404, "PARENT_CATEGORY_NOT_FOUND", "Parent category not found.")
        slug = _slugify(payload.slug or payload.name)
        if self.repo.get_category_by_slug(slug) is not None:
            raise AppException(409, "CATEGORY_SLUG_EXISTS", f"Category slug '{slug}' already exists.")
        cat = Category(
            parent_id=payload.parent_id,
            name=payload.name.strip(),
            slug=slug,
            description=payload.description.strip() if payload.description else None,
            default_gst_rate=payload.default_gst_rate,
            default_commission_rate=payload.default_commission_rate,
            is_active=payload.is_active,
        )
        self.repo.create_category(cat)
        self.db.commit()
        self.db.refresh(cat)
        return CategoryResponse.model_validate(cat)

    def update_admin_category(
        self,
        category_id: uuid.UUID,
        payload: CategoryUpdateRequest,
    ) -> CategoryResponse:
        cat = self.repo.get_category(category_id)
        if cat is None:
            raise AppException(404, "CATEGORY_NOT_FOUND", "Category not found.")
        if payload.parent_id is not None:
            if payload.parent_id == category_id:
                raise AppException(422, "INVALID_PARENT_CATEGORY", "Category cannot be its own parent.")
            if self.repo.get_category(payload.parent_id) is None:
                raise AppException(404, "PARENT_CATEGORY_NOT_FOUND", "Parent category not found.")
            cat.parent_id = payload.parent_id
        if payload.name is not None:
            cat.name = payload.name.strip()
        if payload.description is not None:
            cat.description = payload.description.strip() or None
        if payload.default_gst_rate is not None:
            cat.default_gst_rate = payload.default_gst_rate
        if payload.default_commission_rate is not None:
            cat.default_commission_rate = payload.default_commission_rate
        if payload.is_active is not None:
            cat.is_active = payload.is_active
        self.db.commit()
        self.db.refresh(cat)
        return CategoryResponse.model_validate(cat)

    def list_pending_products(self) -> list[SellerCatalogProductSummary]:
        return [self._to_seller_product_summary(p) for p in self.repo.list_pending_products()]

    def moderate_product(
        self,
        ctx: AuthContext,
        product_id: uuid.UUID,
        payload: AdminProductModerationRequest,
    ) -> SellerCatalogProductSummary:
        product = self.repo.get_product_by_id(product_id)
        if product is None:
            raise AppException(404, "PRODUCT_NOT_FOUND", "Catalog product not found.")
        product.moderation_status = payload.moderation_status
        product.moderation_notes = payload.moderation_notes.strip() if payload.moderation_notes else None
        if payload.moderation_status == "approved":
            product.approved_by = ctx.profile.id
            product.approved_at = datetime.now(timezone.utc)
        self.db.commit()
        loaded = self.repo.get_product_by_id(product.id)
        assert loaded is not None
        return self._to_seller_product_summary(loaded)

    def list_pending_listings(self) -> list[SellerListingResponse]:
        return [self._to_seller_listing_response(l) for l in self.repo.list_pending_listings()]

    def approve_listing(
        self,
        ctx: AuthContext,
        listing_id: uuid.UUID,
        payload: AdminListingApprovalRequest,
    ) -> SellerListingResponse:
        listing = self.repo.get_listing_by_id(listing_id)
        if listing is None:
            raise AppException(404, "LISTING_NOT_FOUND", "Seller listing not found.")
        if payload.approval_status == "approved" and (
            listing.variant.product.moderation_status != "approved" or not listing.variant.product.is_active
        ):
            raise AppException(
                400,
                "PRODUCT_NOT_APPROVED",
                "Cannot approve a listing until its parent catalog product is approved and active.",
            )
        listing.approval_status = payload.approval_status
        listing.rejection_reason = payload.rejection_reason.strip() if payload.rejection_reason else None
        if payload.approval_status == "approved":
            listing.approved_by = ctx.profile.id
            listing.approved_at = datetime.now(timezone.utc)
        self.db.commit()
        loaded = self.repo.get_listing_by_id(listing.id)
        assert loaded is not None
        return self._to_seller_listing_response(loaded)
