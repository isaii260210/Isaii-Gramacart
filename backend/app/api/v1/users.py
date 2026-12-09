"""Authenticated user profile and delivery address endpoints (/api/v1/users)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, get_current_user_context
from app.schemas.auth import (
    AddressCreateRequest,
    AddressResponse,
    AddressUpdateRequest,
    UpdateProfileRequest,
    UserProfileResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/users", tags=["Users & Addresses"])


@router.patch("/me", response_model=UserProfileResponse, summary="Update own user profile")
def update_my_profile(
    payload: UpdateProfileRequest,
    ctx: AuthContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    profile = AuthService(db).update_profile(ctx, payload)
    return UserProfileResponse.model_validate(profile)


@router.get("/me/addresses", response_model=list[AddressResponse], summary="List own delivery addresses")
def list_my_addresses(
    ctx: AuthContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> list[AddressResponse]:
    rows = AuthService(db).list_addresses(ctx)
    return [AddressResponse.model_validate(addr) for addr in rows]


@router.post(
    "/me/addresses",
    response_model=AddressResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create own delivery address",
)
def create_my_address(
    payload: AddressCreateRequest,
    ctx: AuthContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> AddressResponse:
    created = AuthService(db).create_address(ctx, payload)
    return AddressResponse.model_validate(created)


@router.patch(
    "/me/addresses/{address_id}",
    response_model=AddressResponse,
    summary="Update own delivery address",
)
def update_my_address(
    address_id: uuid.UUID,
    payload: AddressUpdateRequest,
    ctx: AuthContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> AddressResponse:
    updated = AuthService(db).update_address(ctx, address_id, payload)
    return AddressResponse.model_validate(updated)


@router.delete(
    "/me/addresses/{address_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete own delivery address",
)
def delete_my_address(
    address_id: uuid.UUID,
    ctx: AuthContext = Depends(get_current_user_context),
    db: Session = Depends(get_db),
) -> Response:
    AuthService(db).delete_address(ctx, address_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
