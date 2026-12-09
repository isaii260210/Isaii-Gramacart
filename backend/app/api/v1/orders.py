"""Customer checkout, order history, cancellation, and shipment tracking endpoints (/api/v1/orders)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, require_customer
from app.core.exceptions import AppException
from app.schemas.common import PaginatedResponse
from app.schemas.orders import (
    CheckoutRequest,
    CheckoutResponse,
    OrderCancelRequest,
    OrderDetailResponse,
    OrderSummaryResponse,
    ShipmentTrackingEventResponse,
)
from app.services.order_service import OrderService

router = APIRouter(prefix="/orders", tags=["Customer Orders & Checkout"])


@router.post(
    "/checkout",
    response_model=CheckoutResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Atomically validate cart, reserve pickable stock, freeze prices/taxes, and place order",
)
def checkout_order(
    payload: CheckoutRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: AuthContext = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CheckoutResponse:
    if idempotency_key is None or not idempotency_key.strip():
        raise AppException(
            422,
            "IDEMPOTENCY_KEY_REQUIRED",
            "Missing required Idempotency-Key header for checkout.",
        )
    return OrderService(db).checkout(ctx, payload, idempotency_key=idempotency_key)


@router.get(
    "",
    response_model=PaginatedResponse[OrderSummaryResponse],
    summary="List authenticated customer's order history",
)
def list_my_orders(
    order_status: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    ctx: AuthContext = Depends(require_customer),
    db: Session = Depends(get_db),
) -> PaginatedResponse[OrderSummaryResponse]:
    return OrderService(db).list_orders(ctx, status=order_status, page=page, page_size=page_size)


@router.get(
    "/{order_id}",
    response_model=OrderDetailResponse,
    summary="Get full order details, items, payment status, shipments, and status timeline",
)
def get_my_order_detail(
    order_id: uuid.UUID,
    ctx: AuthContext = Depends(require_customer),
    db: Session = Depends(get_db),
) -> OrderDetailResponse:
    return OrderService(db).get_order_detail(ctx, order_id)


@router.post(
    "/{order_id}/cancel",
    response_model=OrderDetailResponse,
    summary="Cancel an order before dispatch and atomically release reserved stock",
)
def cancel_my_order(
    order_id: uuid.UUID,
    payload: OrderCancelRequest | None = None,
    ctx: AuthContext = Depends(require_customer),
    db: Session = Depends(get_db),
) -> OrderDetailResponse:
    return OrderService(db).cancel_order(ctx, order_id, payload or OrderCancelRequest())


@router.get(
    "/{order_id}/shipments/{shipment_id}/tracking",
    response_model=list[ShipmentTrackingEventResponse],
    summary="Get tracking timeline events for one shipment of the customer's order",
)
def get_order_shipment_tracking(
    order_id: uuid.UUID,
    shipment_id: uuid.UUID,
    ctx: AuthContext = Depends(require_customer),
    db: Session = Depends(get_db),
) -> list[ShipmentTrackingEventResponse]:
    detail = OrderService(db).get_order_detail(ctx, order_id)
    for shp in detail.shipments:
        if shp.id == shipment_id:
            return shp.tracking_events
    raise AppException(404, "SHIPMENT_NOT_FOUND", "Shipment not found for this order.")
