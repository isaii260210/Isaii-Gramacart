"""Admin governance endpoints (/api/v1/admin): warehouses, categories, and catalog/listing moderation."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, require_admin
from app.schemas.catalog import (
    AdminListingApprovalRequest,
    AdminProductModerationRequest,
    CategoryCreateRequest,
    CategoryResponse,
    CategoryUpdateRequest,
    SellerCatalogProductSummary,
    SellerListingResponse,
)
from app.schemas.portals import WarehouseSummaryResponse
from app.schemas.seller_onboarding import (
    AdminDocumentReviewRequest,
    AdminSellerDecisionRequest,
    AdminSellerDetailResponse,
    AdminSellerListItem,
    SellerDocumentDetail,
)
from app.services.catalog_service import CatalogService
from app.services.portal_foundation_service import PortalFoundationService
from app.services.seller_onboarding_service import SellerOnboardingService

router = APIRouter(prefix="/admin", tags=["Admin Governance"])


@router.get(
    "/sellers",
    response_model=list[AdminSellerListItem],
    summary="List seller onboarding applications (Admin only)",
)
def list_admin_sellers(
    onboarding_status: str | None = Query(default=None),
    _ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AdminSellerListItem]:
    return SellerOnboardingService(db).list_sellers_for_admin(onboarding_status=onboarding_status)


@router.get(
    "/sellers/{seller_id}",
    response_model=AdminSellerDetailResponse,
    summary="Inspect seller onboarding profile, documents, and audit history (Admin only)",
)
def get_admin_seller_detail(
    seller_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminSellerDetailResponse:
    return SellerOnboardingService(db).get_seller_detail_for_admin(seller_id)


@router.patch(
    "/sellers/{seller_id}/documents/{document_id}",
    response_model=SellerDocumentDetail,
    summary="Verify or reject a seller KYC document (Admin only)",
)
def review_admin_seller_document(
    seller_id: uuid.UUID,
    document_id: uuid.UUID,
    payload: AdminDocumentReviewRequest,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SellerDocumentDetail:
    return SellerOnboardingService(db).review_document(ctx, seller_id, document_id, payload)


@router.post(
    "/sellers/{seller_id}/decision",
    response_model=AdminSellerDetailResponse,
    summary="Approve, reject, suspend, or mark seller onboarding under review (Admin only)",
)
def decide_admin_seller(
    seller_id: uuid.UUID,
    payload: AdminSellerDecisionRequest,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminSellerDetailResponse:
    return SellerOnboardingService(db).decide_seller(ctx, seller_id, payload)


@router.get(
    "/warehouses",
    response_model=list[WarehouseSummaryResponse],
    summary="List all GramaKart central warehouses (Admin only)",
)
def list_admin_warehouses(
    _ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[WarehouseSummaryResponse]:
    return PortalFoundationService(db).list_admin_warehouses()


@router.get(
    "/catalog/categories",
    response_model=list[CategoryResponse],
    summary="List all categories including inactive (Admin only)",
)
def list_admin_categories(
    _ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[CategoryResponse]:
    return CatalogService(db).list_admin_categories()


@router.post(
    "/catalog/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new marketplace product category (Admin only)",
)
def create_admin_category(
    payload: CategoryCreateRequest,
    _ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    return CatalogService(db).create_admin_category(payload)


@router.patch(
    "/catalog/categories/{category_id}",
    response_model=CategoryResponse,
    summary="Update marketplace category details or rates (Admin only)",
)
def update_admin_category(
    category_id: uuid.UUID,
    payload: CategoryUpdateRequest,
    _ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    return CatalogService(db).update_admin_category(category_id, payload)


@router.get(
    "/catalog/products/pending",
    response_model=list[SellerCatalogProductSummary],
    summary="List seller-proposed catalog products awaiting moderation (Admin only)",
)
def list_pending_catalog_products(
    _ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[SellerCatalogProductSummary]:
    return CatalogService(db).list_pending_products()


@router.patch(
    "/catalog/products/{product_id}/moderation",
    response_model=SellerCatalogProductSummary,
    summary="Approve, reject, or archive a canonical catalog product (Admin only)",
)
def moderate_catalog_product(
    product_id: uuid.UUID,
    payload: AdminProductModerationRequest,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SellerCatalogProductSummary:
    return CatalogService(db).moderate_product(ctx, product_id, payload)


@router.get(
    "/listings/pending",
    response_model=list[SellerListingResponse],
    summary="List pending seller listings awaiting approval (Admin only)",
)
def list_pending_seller_listings(
    _ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[SellerListingResponse]:
    return CatalogService(db).list_pending_listings()


@router.patch(
    "/listings/{listing_id}/approval",
    response_model=SellerListingResponse,
    summary="Approve, reject, or suspend a seller offer listing (Admin only)",
)
def approve_seller_listing(
    listing_id: uuid.UUID,
    payload: AdminListingApprovalRequest,
    ctx: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SellerListingResponse:
    return CatalogService(db).approve_listing(ctx, listing_id, payload)
