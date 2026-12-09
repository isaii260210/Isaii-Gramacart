"""Business service for geography lookup and Tamil Nadu serviceability checks."""

from __future__ import annotations

import re
import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.repositories.geography_repository import GeographyRepository
from app.schemas.common import PaginatedResponse
from app.schemas.geography import (
    DistrictResponse,
    PincodeLookupResponse,
    ServiceabilityHubSchema,
    StateResponse,
)

INDIAN_PINCODE_RE = re.compile(r"^[1-9][0-9]{5}$")


class GeographyService:
    """Provides Tamil Nadu and pan-India geography lookups and warehouse ETA info."""

    def __init__(self, db: Session) -> None:
        self.repo = GeographyRepository(db)

    def list_states(
        self,
        *,
        launch_active_only: bool,
        page: int,
        page_size: int,
    ) -> PaginatedResponse[StateResponse]:
        items, total = self.repo.list_states(
            launch_active_only=launch_active_only,
            page=page,
            page_size=page_size,
        )
        return PaginatedResponse.create(
            items=[StateResponse.model_validate(s) for s in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def list_districts(
        self,
        *,
        state_id: uuid.UUID | None,
        page: int,
        page_size: int,
    ) -> PaginatedResponse[DistrictResponse]:
        items, total = self.repo.list_districts(
            state_id=state_id,
            page=page,
            page_size=page_size,
        )
        return PaginatedResponse.create(
            items=[DistrictResponse.model_validate(d) for d in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def lookup_pincode(self, code: str) -> PincodeLookupResponse:
        cleaned = code.strip()
        if not INDIAN_PINCODE_RE.match(cleaned):
            raise AppException(
                422,
                "INVALID_PINCODE_FORMAT",
                "PIN code must be a valid 6-digit Indian postal code (cannot start with 0).",
            )

        pincode = self.repo.get_pincode_by_code(cleaned)
        if pincode is None:
            raise AppException(404, "PINCODE_NOT_FOUND", f"PIN code {cleaned} is not registered.")

        primary_hub: ServiceabilityHubSchema | None = None
        if pincode.is_serviceable:
            svc = self.repo.get_primary_serviceability(pincode.district_id)
            if svc is not None and svc.warehouse.is_active:
                primary_hub = ServiceabilityHubSchema(
                    warehouse_id=svc.warehouse.id,
                    warehouse_code=svc.warehouse.code,
                    warehouse_name=svc.warehouse.name,
                    warehouse_city=svc.warehouse.city,
                    priority=svc.priority,
                    estimated_delivery_days=svc.estimated_delivery_days,
                    base_shipping_fee=svc.base_shipping_fee,
                )

        return PincodeLookupResponse(
            id=pincode.id,
            code=pincode.code,
            locality_name=pincode.locality_name,
            is_serviceable=pincode.is_serviceable,
            district=DistrictResponse.model_validate(pincode.district),
            state=StateResponse.model_validate(pincode.district.state),
            primary_warehouse=primary_hub,
        )
