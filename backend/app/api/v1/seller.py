"""Seller portal endpoints (/api/v1/seller): onboarding status, shared catalog, and listings."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user_context, require_approved_seller
from app.core.storage import StorageClient, get_storage_client
from app.schemas.catalog import (
    CatalogProposalRequest,
    SellerCatalogProductSummary,
    SellerListingCreateRequest,
    SellerListingResponse,
    SellerListingUpdateRequest,
)
from app.schemas.inventory import (
    InboundShipmentResponse,
    SellerInboundCreateRequest,
    SellerInventoryListResponse,
    SellerWarehouseHubResponse,
)
from app.schemas.seller_onboarding import (
    SellerDocumentDetail,
    SellerDocumentRegisterRequest,
    SellerOnboardingDetailResponse,
    SellerOnboardingUpsertRequest,
    SellerSignedDownloadResponse,
    SellerUploadUrlRequest,
    SellerUploadUrlResponse,
)
from app.services.catalog_service import CatalogService
from app.services.inventory_service import InventoryService
from app.services.seller_onboarding_service import SellerOnboardingService

router = APIRouter(prefix="/seller", tags=["Seller Portal"])


@router.get(
    "/onboarding/status",
    response_model=SellerOnboardingDetailResponse,
    summary="Get authenticated seller owner's onboarding status and documents",
)
def get_seller_onboarding_status(
    ctx: AuthContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> SellerOnboardingDetailResponse:
    return SellerOnboardingService(db).get_my_status(ctx)


@router.post(
    "/onboarding",
    response_model=SellerOnboardingDetailResponse,
    summary="Create or update own seller KYC onboarding profile (draft/pending/rejected)",
)
def upsert_seller_onboarding(
    payload: SellerOnboardingUpsertRequest,
    ctx: AuthContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> SellerOnboardingDetailResponse:
    return SellerOnboardingService(db).upsert_onboarding(ctx, payload)


@router.post(
    "/documents/upload-url",
    response_model=SellerUploadUrlResponse,
    summary="Generate short-lived private upload URL in seller-documents bucket",
)
def create_seller_document_upload_url(
    payload: SellerUploadUrlRequest,
    ctx: AuthContext = Depends(get_current_user_context),
    storage_client: StorageClient = Depends(get_storage_client),
    db: Session = Depends(get_db),
) -> SellerUploadUrlResponse:
    return SellerOnboardingService(db).create_document_upload_url(ctx, payload, storage_client)


@router.post(
    "/documents",
    response_model=SellerDocumentDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Register uploaded private seller KYC document metadata",
)
def register_seller_document(
    payload: SellerDocumentRegisterRequest,
    ctx: AuthContext = Depends(get_current_user_context),
    storage_client: StorageClient = Depends(get_storage_client),
    db: Session = Depends(get_db),
) -> SellerDocumentDetail:
    return SellerOnboardingService(db).register_document(ctx, payload, storage_client)


@router.get(
    "/documents/{document_id}/download-url",
    response_model=SellerSignedDownloadResponse,
    summary="Issue short-lived signed download URL for private KYC document (owner or admin)",
)
def get_seller_document_download_url(
    document_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user_context),
    storage_client: StorageClient = Depends(get_storage_client),
    db: Session = Depends(get_db),
) -> SellerSignedDownloadResponse:
    return SellerOnboardingService(db).get_document_download_url(ctx, document_id, storage_client)


@router.post(
    "/onboarding/submit",
    response_model=SellerOnboardingDetailResponse,
    summary="Validate required KYC documents and submit onboarding for Admin review",
)
def submit_seller_onboarding(
    ctx: AuthContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> SellerOnboardingDetailResponse:
    return SellerOnboardingService(db).submit_onboarding(ctx)


@router.get(
    "/catalog/search",
    response_model=list[SellerCatalogProductSummary],
    summary="Search approved canonical catalog products and variants before creating offers",
)
def search_shared_catalog(
    q: str | None = Query(default=None, max_length=120),
    _ctx: AuthContext = Depends(require_approved_seller),
    db: Session = Depends(get_db),
) -> list[SellerCatalogProductSummary]:
    return CatalogService(db).search_shared_catalog_for_seller(q)


@router.post(
    "/catalog/proposals",
    response_model=SellerCatalogProductSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Propose a new canonical catalog product with initial variants",
)
def propose_catalog_product(
    payload: CatalogProposalRequest,
    ctx: AuthContext = Depends(require_approved_seller),
    db: Session = Depends(get_db),
) -> SellerCatalogProductSummary:
    return CatalogService(db).propose_catalog_product(ctx, payload)


@router.get(
    "/listings",
    response_model=list[SellerListingResponse],
    summary="List current seller's own price offers",
)
def list_my_listings(
    ctx: AuthContext = Depends(require_approved_seller),
    db: Session = Depends(get_db),
) -> list[SellerListingResponse]:
    return CatalogService(db).list_my_listings(ctx)


@router.post(
    "/listings",
    response_model=SellerListingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new seller offer on an approved catalog product variant",
)
def create_seller_listing(
    payload: SellerListingCreateRequest,
    ctx: AuthContext = Depends(require_approved_seller),
    db: Session = Depends(get_db),
) -> SellerListingResponse:
    return CatalogService(db).create_seller_listing(ctx, payload)


@router.patch(
    "/listings/{listing_id}",
    response_model=SellerListingResponse,
    summary="Update own seller listing price, quantities, or active state",
)
def update_seller_listing(
    listing_id: uuid.UUID,
    payload: SellerListingUpdateRequest,
    ctx: AuthContext = Depends(require_approved_seller),
    db: Session = Depends(get_db),
) -> SellerListingResponse:
    return CatalogService(db).update_seller_listing(ctx, listing_id, payload)


@router.get(
    "/warehouses",
    response_model=list[SellerWarehouseHubResponse],
    summary="List active GramaKart fulfillment hubs (restricted DTO) for inbound ASN creation",
)
def list_seller_target_warehouses(
    _ctx: AuthContext = Depends(require_approved_seller),
    db: Session = Depends(get_db),
) -> list[SellerWarehouseHubResponse]:
    return InventoryService(db).list_seller_warehouses()


@router.get(
    "/inventory",
    response_model=SellerInventoryListResponse,
    summary="List read-only warehouse inventory owned strictly by the authenticated seller",
)
def list_seller_inventory(
    ctx: AuthContext = Depends(require_approved_seller),
    db: Session = Depends(get_db),
) -> SellerInventoryListResponse:
    return InventoryService(db).list_seller_inventory(ctx)


@router.get(
    "/inbound-shipments",
    response_model=list[InboundShipmentResponse],
    summary="List current seller's inbound shipments (ASNs)",
)
def list_seller_inbound_shipments(
    ctx: AuthContext = Depends(require_approved_seller),
    db: Session = Depends(get_db),
) -> list[InboundShipmentResponse]:
    return InventoryService(db).list_seller_inbounds(ctx)


@router.post(
    "/inbound-shipments",
    response_model=InboundShipmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new seller inbound shipment notice (ASN) targeting an active hub",
)
def create_seller_inbound_shipment(
    payload: SellerInboundCreateRequest,
    ctx: AuthContext = Depends(require_approved_seller),
    db: Session = Depends(get_db),
) -> InboundShipmentResponse:
    return InventoryService(db).create_seller_inbound(ctx, payload)


@router.post(
    "/inbound-shipments/{inbound_id}/submit",
    response_model=InboundShipmentResponse,
    summary="Submit a draft seller inbound shipment for warehouse receiving",
)
def submit_seller_inbound_shipment(
    inbound_id: uuid.UUID,
    ctx: AuthContext = Depends(require_approved_seller),
    db: Session = Depends(get_db),
) -> InboundShipmentResponse:
    return InventoryService(db).submit_seller_inbound(ctx, inbound_id)
