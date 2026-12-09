"""Simulated payment confirmation endpoints (/api/v1/payments)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, require_customer
from app.schemas.orders import OrderDetailResponse, PaymentConfirmRequest
from app.services.order_service import OrderService

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post(
    "/{order_id}/confirm",
    response_model=OrderDetailResponse,
    summary="Confirm or fail simulated payment for a customer-owned pending order",
)
def confirm_simulated_payment(
    order_id: uuid.UUID,
    payload: PaymentConfirmRequest | None = None,
    ctx: AuthContext = Depends(require_customer),
    db: Session = Depends(get_db),
) -> OrderDetailResponse:
    return OrderService(db).confirm_payment(ctx, order_id, payload or PaymentConfirmRequest())
