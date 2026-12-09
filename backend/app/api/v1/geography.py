"""Public Tamil Nadu and pan-India geography endpoints (/api/v1/geography)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.geography import DistrictResponse, PincodeLookupResponse, StateResponse
from app.services.geography_service import GeographyService

router = APIRouter(prefix="/geography", tags=["Geography"])


@router.get("/states", response_model=PaginatedResponse[StateResponse], summary="List Indian states")
def list_states(
    launch_active_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StateResponse]:
    return GeographyService(db).list_states(
        launch_active_only=launch_active_only,
        page=page,
        page_size=page_size,
    )


@router.get("/districts", response_model=PaginatedResponse[DistrictResponse], summary="List districts")
def list_districts(
    state_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[DistrictResponse]:
    return GeographyService(db).list_districts(
        state_id=state_id,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/pincodes/{code}",
    response_model=PincodeLookupResponse,
    summary="Lookup 6-digit Indian PIN code and primary GramaKart hub SLA",
)
def lookup_pincode(
    code: str,
    db: Session = Depends(get_db),
) -> PincodeLookupResponse:
    return GeographyService(db).lookup_pincode(code)
