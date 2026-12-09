"""Public customer storefront catalog, search, offer comparison, and reviews (/api/v1/catalog)."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.catalog import (
    CategoryResponse,
    ProductDetailResponse,
    ProductReviewItem,
    StorefrontProductCard,
)
from app.schemas.common import PaginatedResponse
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/catalog", tags=["Storefront Catalog"])


@router.get(
    "/categories",
    response_model=list[CategoryResponse],
    summary="List active marketplace categories",
)
def list_categories(db: Session = Depends(get_db)) -> list[CategoryResponse]:
    return CatalogService(db).list_public_categories()


@router.get(
    "/products",
    response_model=PaginatedResponse[StorefrontProductCard],
    summary="Search and filter canonical catalog products with aggregated offer pricing and stock",
)
def list_products(
    q: str | None = Query(default=None, max_length=120),
    category_id: uuid.UUID | None = Query(default=None),
    district_id: uuid.UUID | None = Query(default=None),
    min_price: Decimal | None = Query(default=None, ge=Decimal("0")),
    max_price: Decimal | None = Query(default=None, ge=Decimal("0")),
    in_stock_only: bool = Query(default=False),
    pincode: str | None = Query(default=None, max_length=6),
    sort: Literal["relevance", "price_asc", "price_desc", "rating"] = Query(default="relevance"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StorefrontProductCard]:
    return CatalogService(db).list_products(
        q=q,
        category_id=category_id,
        district_id=district_id,
        min_price=min_price,
        max_price=max_price,
        in_stock_only=in_stock_only,
        pincode=pincode,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/products/{product_id_or_slug}",
    response_model=ProductDetailResponse,
    summary="Get canonical product details, variants, and multi-seller offers",
)
def get_product_detail(
    product_id_or_slug: str,
    pincode: str | None = Query(default=None, max_length=6),
    db: Session = Depends(get_db),
) -> ProductDetailResponse:
    return CatalogService(db).get_product_detail(product_id_or_slug, pincode=pincode)


@router.get(
    "/products/{product_id}/reviews",
    response_model=PaginatedResponse[ProductReviewItem],
    summary="List visible customer reviews for a product",
)
def list_product_reviews(
    product_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProductReviewItem]:
    return CatalogService(db).list_product_reviews(product_id, page=page, page_size=page_size)
