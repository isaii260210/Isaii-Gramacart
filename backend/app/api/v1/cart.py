"""Authenticated customer shopping cart endpoints (/api/v1/cart)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, require_customer
from app.schemas.cart import CartItemAddRequest, CartItemUpdateRequest, CartResponse
from app.services.cart_service import CartService

router = APIRouter(prefix="/cart", tags=["Customer Cart"])


@router.get("", response_model=CartResponse, summary="Get customer cart with live seller pricing and stock")
def get_cart(
    pincode: str | None = Query(default=None, max_length=6),
    ctx: AuthContext = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CartResponse:
    return CartService(db).get_cart(ctx, pincode=pincode)


@router.post(
    "/items",
    response_model=CartResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an approved seller offer to cart",
)
def add_cart_item(
    payload: CartItemAddRequest,
    pincode: str | None = Query(default=None, max_length=6),
    ctx: AuthContext = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CartResponse:
    return CartService(db).add_item(ctx, payload, pincode=pincode)


@router.patch(
    "/items/{cart_item_id}",
    response_model=CartResponse,
    summary="Update cart item quantity (or remove when quantity=0)",
)
def update_cart_item(
    cart_item_id: uuid.UUID,
    payload: CartItemUpdateRequest,
    pincode: str | None = Query(default=None, max_length=6),
    ctx: AuthContext = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CartResponse:
    return CartService(db).update_item(ctx, cart_item_id, payload, pincode=pincode)


@router.delete(
    "/items/{cart_item_id}",
    response_model=CartResponse,
    summary="Remove a single item from cart",
)
def delete_cart_item(
    cart_item_id: uuid.UUID,
    pincode: str | None = Query(default=None, max_length=6),
    ctx: AuthContext = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CartResponse:
    return CartService(db).delete_item(ctx, cart_item_id, pincode=pincode)


@router.delete("", response_model=CartResponse, summary="Clear all items from customer cart")
def clear_cart(
    ctx: AuthContext = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CartResponse:
    return CartService(db).clear_cart(ctx)
