"""Service layer for Phase 2B RBAC-scoped Seller, Warehouse, and Admin foundations."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.core.exceptions import AppException
from app.repositories.user_repository import UserRepository
from app.repositories.warehouse_repository import WarehouseRepository
from app.schemas.portals import (
    SellerDocumentSummary,
    SellerOnboardingStatusResponse,
    SellerStatusHistorySummary,
    WarehouseSummaryResponse,
    WarehouseZoneResponse,
)


class PortalFoundationService:
    """Enforces strict object-level ownership and warehouse assignments."""

    def __init__(self, db: Session) -> None:
        self.users = UserRepository(db)
        self.warehouses = WarehouseRepository(db)

    def get_my_seller_onboarding_status(self, ctx: AuthContext) -> SellerOnboardingStatusResponse:
        seller = self.users.get_seller_with_details(ctx.profile.id)
        if seller is None:
            raise AppException(
                404,
                "SELLER_PROFILE_NOT_FOUND",
                "No seller onboarding profile exists for this account yet.",
            )
        return SellerOnboardingStatusResponse(
            id=seller.id,
            business_name=seller.business_name,
            legal_name=seller.legal_name,
            seller_type=seller.seller_type,
            onboarding_status=seller.onboarding_status,
            rejection_reason=seller.rejection_reason,
            documents=[SellerDocumentSummary.model_validate(d) for d in seller.documents],
            status_history=[SellerStatusHistorySummary.model_validate(h) for h in seller.status_history],
        )

    def list_my_warehouses(self, ctx: AuthContext) -> list[WarehouseSummaryResponse]:
        if ctx.has_role("admin"):
            rows = self.warehouses.list_all()
        else:
            rows = self.warehouses.list_by_ids(ctx.assigned_warehouse_ids)
        return [WarehouseSummaryResponse.model_validate(w) for w in rows]

    def list_warehouse_zones(self, warehouse_id: uuid.UUID) -> list[WarehouseZoneResponse]:
        if self.warehouses.get_warehouse(warehouse_id) is None:
            raise AppException(404, "WAREHOUSE_NOT_FOUND", "Warehouse not found.")
        zones = self.warehouses.list_zones(warehouse_id)
        return [WarehouseZoneResponse.model_validate(z) for z in zones]

    def list_admin_warehouses(self) -> list[WarehouseSummaryResponse]:
        return [WarehouseSummaryResponse.model_validate(w) for w in self.warehouses.list_all()]
