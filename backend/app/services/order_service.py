"""Business service layer for transactional checkout, idempotency, simulated payments, and customer orders."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import AuthContext
from app.core.exceptions import AppException
from app.models.catalog import Category
from app.models.finance import Payment
from app.models.orders import (
    Order,
    OrderItem,
    OrderStatusHistory,
    PickTask,
    PickTaskItem,
    ShipmentTrackingEvent,
)
from app.models.warehouse import InventoryBalance, InventoryMovement, StockReservation
from app.repositories.cart_repository import CartRepository
from app.repositories.geography_repository import GeographyRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.user_repository import UserRepository
from app.schemas.common import PaginatedResponse
from app.schemas.orders import (
    CheckoutRequest,
    CheckoutResponse,
    CustomerShipmentSummaryResponse,
    OrderCancelRequest,
    OrderDetailResponse,
    OrderItemResponse,
    OrderStatusHistoryResponse,
    OrderSummaryResponse,
    PaymentConfirmRequest,
    PaymentSummaryResponse,
    ShipmentItemResponse,
    ShipmentTrackingEventResponse,
)


def _money(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


class OrderService:
    """Handles atomic checkout stock locking, payment transitions, and customer order lifecycle."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.carts = CartRepository(db)
        self.users = UserRepository(db)
        self.geography = GeographyRepository(db)
        self.orders = OrderRepository(db)

    def _serialize_payment(self, payment: Payment | None) -> PaymentSummaryResponse | None:
        if payment is None:
            return None
        return PaymentSummaryResponse(
            id=payment.id,
            payment_provider=payment.payment_provider,
            provider_order_id=payment.provider_order_id,
            provider_payment_id=payment.provider_payment_id,
            amount=payment.amount,
            currency=payment.currency,
            payment_method=payment.payment_method,
            status=payment.status,
            failure_reason=payment.failure_reason,
            paid_at=payment.paid_at,
        )

    def _serialize_checkout_response(self, order: Order) -> CheckoutResponse:
        payment = self.orders.get_payment_for_order(order.id)
        if payment is None:
            raise AppException(500, "PAYMENT_RECORD_MISSING", "Payment record missing for order.")
        reservations = self.orders.list_reservations_for_order(order.id, statuses=("active",))
        expires_at = min((r.expires_at for r in reservations if r.expires_at is not None), default=None)
        return CheckoutResponse(
            order_id=order.id,
            order_number=order.order_number,
            status=order.status,
            payment_status=order.payment_status,
            subtotal_amount=order.subtotal_amount,
            tax_amount=order.tax_amount,
            shipping_amount=order.shipping_amount,
            discount_amount=order.discount_amount,
            total_amount=order.total_amount,
            currency=order.currency,
            reservation_expires_at=expires_at,
            payment=self._serialize_payment(payment),  # type: ignore[arg-type]
        )

    def _release_reservations(
        self,
        reservations: list[StockReservation],
        *,
        balances_by_id: dict[uuid.UUID, InventoryBalance],
        order_id: uuid.UUID,
        new_status: str,
        reason: str,
        performed_by: uuid.UUID | None,
        now: datetime,
    ) -> None:
        for res in reservations:
            if res.status not in ("active", "committed", "picked"):
                continue
            bal = balances_by_id.get(res.inventory_balance_id)
            if bal is None:
                raise AppException(500, "BALANCE_NOT_FOUND", "Linked inventory balance not found.")
            if bal.qty_reserved < res.quantity:
                raise AppException(
                    409,
                    "RESERVATION_INVARIANT_ERROR",
                    "Reserved quantity invariant violated during reservation release.",
                )
            bal.qty_reserved -= res.quantity
            res.status = new_status
            res.released_at = now
            res.release_reason = reason
            self.orders.add_movement(
                InventoryMovement(
                    inventory_balance_id=bal.id,
                    seller_id=bal.seller_id,
                    variant_id=bal.variant_id,
                    warehouse_id=bal.warehouse_id,
                    bin_id=bal.bin_id,
                    lot_id=bal.lot_id,
                    movement_type="release_reservation",
                    qty_on_hand_delta=0,
                    qty_reserved_delta=-res.quantity,
                    balance_on_hand_after=bal.qty_on_hand,
                    balance_reserved_after=bal.qty_reserved,
                    reference_type="order",
                    reference_id=order_id,
                    reason=reason,
                    performed_by=performed_by,
                )
            )

    def _expire_stale_orders_for_balances(
        self,
        balance_ids: list[uuid.UUID],
        *,
        now: datetime,
    ) -> None:
        # Resolve candidate expired order IDs without holding InventoryBalance locks first,
        # then acquire locks top-down (Order -> Payment -> StockReservation -> InventoryBalance)
        # so lock order matches confirm_payment and cancel_order and cannot deadlock.
        stale_order_ids = self.orders.find_expired_order_ids_for_balances(balance_ids, now=now)
        for stale_order_id in stale_order_ids:
            stale_order = self.orders.get_order(stale_order_id, for_update=True, with_relations=True)
            if stale_order is None or stale_order.status != "pending_payment":
                continue
            stale_payment = self.orders.get_payment_for_order(stale_order.id, for_update=True)
            res_list = self.orders.list_reservations_for_order(
                stale_order.id, statuses=("active",), for_update=True
            )
            expired_list = [
                r for r in res_list if (exp := _as_utc(r.expires_at)) is not None and exp < now
            ]
            if not expired_list:
                continue
            stale_balances = self.orders.lock_balances_by_ids(
                r.inventory_balance_id for r in expired_list
            )
            self._release_reservations(
                expired_list,
                balances_by_id=stale_balances,
                order_id=stale_order.id,
                new_status="expired",
                reason="Reservation TTL expired before payment capture.",
                performed_by=None,
                now=now,
            )
            stale_order.status = "payment_failed"
            stale_order.payment_status = "failed"
            for oi in stale_order.items:
                oi.fulfilment_status = "cancelled"
            if stale_payment is not None and stale_payment.status in ("initiated", "pending"):
                stale_payment.status = "failed"
                stale_payment.failure_reason = "Reservation TTL expired."
            self.db.add(
                OrderStatusHistory(
                    order_id=stale_order.id,
                    from_status="pending_payment",
                    to_status="payment_failed",
                    notes="Expired unpaid reservation released automatically.",
                    changed_by=None,
                )
            )
        if stale_order_ids:
            self.db.flush()

    def checkout(
        self,
        ctx: AuthContext,
        payload: CheckoutRequest,
        *,
        idempotency_key: str,
    ) -> CheckoutResponse:
        cleaned_key = idempotency_key.strip()
        if len(cleaned_key) < 8 or len(cleaned_key) > 128:
            raise AppException(
                422,
                "IDEMPOTENCY_KEY_REQUIRED",
                "Idempotency-Key header must be between 8 and 128 characters.",
            )

        settings = get_settings()
        if payload.payment_provider == "cod" and not settings.cod_enabled:
            raise AppException(422, "COD_DISABLED", "Cash on Delivery is disabled.")
        if payload.payment_provider == "upi_mock" and not settings.simulated_payments_enabled:
            raise AppException(422, "SIMULATED_PAYMENTS_DISABLED", "Simulated payments are disabled.")

        existing = self.orders.get_order_by_idempotency(ctx.profile.id, cleaned_key)
        if existing is not None:
            return self._serialize_checkout_response(existing)

        address = self.users.get_address_for_user(payload.address_id, ctx.profile.id)
        if address is None:
            raise AppException(404, "ADDRESS_NOT_FOUND", "Delivery address not found for your account.")

        pincode_raw = self.geography.get_pincode_by_id(address.pincode_id)
        pincode = self.geography.get_pincode_by_code(pincode_raw.code) if pincode_raw else None
        if pincode is None or not pincode.is_serviceable:
            raise AppException(
                422,
                "PINCODE_NOT_SERVICEABLE",
                "Selected delivery address PIN code is not currently serviceable.",
            )

        serviceability_entries = self.geography.list_serviceable_entries(pincode.district_id)
        if not serviceability_entries:
            raise AppException(
                422,
                "PINCODE_NOT_SERVICEABLE",
                f"No active fulfillment warehouse currently serves {pincode.district.name}.",
            )
        warehouse_priority_rank = {
            entry.warehouse_id: (entry.priority, idx)
            for idx, entry in enumerate(serviceability_entries)
        }
        shipping_fee_by_wh = {
            entry.warehouse_id: entry.base_shipping_fee for entry in serviceability_entries
        }
        eligible_wh_ids = [entry.warehouse_id for entry in serviceability_entries]

        try:
            # Lock the caller's Cart row first so simultaneous duplicate checkout clicks for the
            # same customer + Idempotency-Key serialize cleanly before inspecting idempotency/cart.
            cart = self.carts.get_cart_by_customer(ctx.profile.id, for_update=True)
            existing_after_lock = self.orders.get_order_by_idempotency(ctx.profile.id, cleaned_key)
            if existing_after_lock is not None:
                self.db.rollback()
                return self._serialize_checkout_response(existing_after_lock)
            if cart is None or not cart.items:
                raise AppException(422, "EMPTY_CART", "Your cart is empty.")

            listings_map = self.carts.load_listings_by_ids([item.listing_id for item in cart.items])
            category_ids = {
                l.variant.product.category_id for l in listings_map.values() if l.variant and l.variant.product
            }

            cat_rows = (
                self.db.scalars(select(Category).where(Category.id.in_(category_ids))).all()
                if category_ids
                else []
            )
            cats_by_id = {c.id: c for c in cat_rows}

            now = datetime.now(timezone.utc)
            ordered_cart_items = sorted(cart.items, key=lambda c: str(c.listing_id))

            validated_lines: list[tuple[int, object, Decimal, Decimal, Decimal, Decimal, Decimal, Decimal]] = []
            required_pairs: set[tuple[uuid.UUID, uuid.UUID]] = set()

            for c_item in ordered_cart_items:
                listing = listings_map.get(c_item.listing_id)
                if listing is None:
                    raise AppException(409, "LISTING_UNAVAILABLE", "One or more cart offers no longer exist.")
                variant = listing.variant
                product = variant.product
                seller = listing.seller
                if (
                    listing.approval_status != "approved"
                    or not listing.is_active
                    or not variant.is_active
                    or product.moderation_status != "approved"
                    or not product.is_active
                    or seller.onboarding_status != "approved"
                ):
                    raise AppException(
                        409,
                        "LISTING_UNAVAILABLE",
                        f"'{product.title}' is no longer active or approved for checkout.",
                    )
                if c_item.quantity < listing.min_order_qty or c_item.quantity > listing.max_order_qty:
                    raise AppException(
                        422,
                        "INVALID_ORDER_QUANTITY",
                        f"Quantity for '{product.title}' must be between {listing.min_order_qty} and {listing.max_order_qty}.",
                    )

                category = cats_by_id.get(product.category_id)
                default_comm = category.default_commission_rate if category else Decimal("10.00")
                comm_rate = self.orders.find_active_commission_rate(
                    seller_id=listing.seller_id,
                    category_id=product.category_id,
                    default_rate=default_comm,
                    now=now,
                )
                line_subtotal = _money(listing.selling_price * c_item.quantity)
                line_tax = _money(line_subtotal * product.gst_rate / Decimal("100"))
                line_total = _money(line_subtotal + line_tax)
                comm_amt = _money(line_subtotal * comm_rate / Decimal("100"))
                seller_net = max(Decimal("0.00"), _money(line_total - comm_amt))

                required_pairs.add((listing.seller_id, listing.variant_id))
                validated_lines.append(
                    (
                        c_item.quantity,
                        listing,
                        line_subtotal,
                        line_tax,
                        line_total,
                        comm_rate,
                        comm_amt,
                        seller_net,
                    )
                )

            eligible_balance_ids = self.orders.find_eligible_balance_ids_for_pairs(
                seller_variant_pairs=required_pairs,
                warehouse_ids=eligible_wh_ids,
            )
            if not eligible_balance_ids:
                raise AppException(
                    409,
                    "INSUFFICIENT_STOCK",
                    "None of the selected items have pickable stock in warehouses serving your PIN code.",
                )

            self._expire_stale_orders_for_balances(eligible_balance_ids, now=now)
            balances_by_id = self.orders.lock_balances_by_ids(eligible_balance_ids)

            lots_map = self.orders.get_lots_map(bal.lot_id for bal in balances_by_id.values())
            bins_map = self.orders.get_bins_map(bal.bin_id for bal in balances_by_id.values())
            warehouses_map = self.orders.get_warehouses_map(bal.warehouse_id for bal in balances_by_id.values())

            today = date.today()
            balances_by_pair: dict[tuple[uuid.UUID, uuid.UUID], list[InventoryBalance]] = defaultdict(list)
            for bal in balances_by_id.values():
                wh = warehouses_map.get(bal.warehouse_id)
                wh_bin = bins_map.get(bal.bin_id)
                lot = lots_map.get(bal.lot_id)
                if not (wh and wh.is_active and wh_bin and wh_bin.is_active and wh_bin.is_pickable):
                    continue
                if not lot or lot.qc_status != "passed":
                    continue
                if lot.expiry_date is not None and lot.expiry_date < today:
                    continue
                if (bal.qty_on_hand - bal.qty_reserved) > 0:
                    balances_by_pair[(bal.seller_id, bal.variant_id)].append(bal)

            for pair_list in balances_by_pair.values():
                pair_list.sort(
                    key=lambda b: (
                        warehouse_priority_rank.get(b.warehouse_id, (9999, 9999)),
                        lots_map[b.lot_id].expiry_date is None,
                        lots_map[b.lot_id].expiry_date or date.max,
                        lots_map[b.lot_id].created_at,
                        str(b.id),
                    )
                )

            allocations_per_line: list[list[tuple[InventoryBalance, int]]] = []
            allocated_warehouse_ids: set[uuid.UUID] = set()

            for qty, listing, *_ in validated_lines:
                candidates = balances_by_pair.get((listing.seller_id, listing.variant_id), [])
                total_avail = sum(max(0, b.qty_on_hand - b.qty_reserved) for b in candidates)
                if total_avail < qty:
                    raise AppException(
                        409,
                        "INSUFFICIENT_STOCK",
                        f"Insufficient available stock for '{listing.variant.product.title}' ({listing.variant.variant_label}): requested {qty}, available {total_avail}.",
                    )

                remaining = qty
                line_allocs: list[tuple[InventoryBalance, int]] = []
                for bal in candidates:
                    if remaining <= 0:
                        break
                    bal_avail = bal.qty_on_hand - bal.qty_reserved
                    if bal_avail <= 0:
                        continue
                    take = min(remaining, bal_avail)
                    line_allocs.append((bal, take))
                    bal.qty_reserved += take
                    allocated_warehouse_ids.add(bal.warehouse_id)
                    remaining -= take
                if remaining > 0:
                    raise AppException(409, "INSUFFICIENT_STOCK", "Failed to allocate required quantity.")
                allocations_per_line.append(line_allocs)

            subtotal_amount = _money(sum((line[2] for line in validated_lines), Decimal("0.00")))
            tax_amount = _money(sum((line[3] for line in validated_lines), Decimal("0.00")))
            shipping_amount = _money(
                sum((shipping_fee_by_wh.get(wid, Decimal("0.00")) for wid in allocated_warehouse_ids), Decimal("0.00"))
            )
            total_amount = _money(subtotal_amount + tax_amount + shipping_amount)

            address_snapshot = {
                "address_id": str(address.id),
                "label": address.label,
                "recipient_name": address.recipient_name,
                "recipient_phone": address.recipient_phone,
                "address_line1": address.address_line1,
                "address_line2": address.address_line2,
                "landmark": address.landmark,
                "city_or_village": address.city_or_village,
                "pincode_id": str(pincode.id),
                "pincode": pincode.code,
                "district_name": pincode.district.name,
                "state_name": pincode.district.state.name,
            }

            order_number = f"GK-{now:%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
            order = Order(
                order_number=order_number,
                customer_id=ctx.profile.id,
                idempotency_key=cleaned_key,
                shipping_address_snapshot=address_snapshot,
                delivery_pincode_id=pincode.id,
                status="pending_payment",
                payment_status="pending",
                subtotal_amount=subtotal_amount,
                tax_amount=tax_amount,
                shipping_amount=shipping_amount,
                discount_amount=Decimal("0.00"),
                total_amount=total_amount,
                currency="INR",
                placed_at=now,
            )
            self.db.add(order)
            self.db.flush()

            res_expires_at = now + timedelta(minutes=settings.reservation_ttl_minutes)
            for idx, (qty, listing, _sub, line_tax, line_tot, comm_rate, comm_amt, seller_net) in enumerate(
                validated_lines
            ):
                variant = listing.variant
                product = variant.product
                seller = listing.seller
                order_item = OrderItem(
                    order_id=order.id,
                    listing_id=listing.id,
                    variant_id=listing.variant_id,
                    seller_id=listing.seller_id,
                    product_title_snapshot=product.title,
                    variant_label_snapshot=variant.variant_label,
                    sku_snapshot=variant.sku_code,
                    seller_name_snapshot=seller.business_name,
                    quantity=qty,
                    unit_mrp_snapshot=listing.mrp,
                    unit_price_snapshot=listing.selling_price,
                    gst_rate_snapshot=product.gst_rate,
                    tax_amount=line_tax,
                    line_total=line_tot,
                    commission_rate_snapshot=comm_rate,
                    commission_amount=comm_amt,
                    seller_net_amount=seller_net,
                    fulfilment_status="pending",
                )
                self.db.add(order_item)
                self.db.flush()

                for bal, take in allocations_per_line[idx]:
                    self.db.add(
                        StockReservation(
                            order_id=order.id,
                            order_item_id=order_item.id,
                            inventory_balance_id=bal.id,
                            quantity=take,
                            status="active",
                            expires_at=res_expires_at,
                        )
                    )
                    self.orders.add_movement(
                        InventoryMovement(
                            inventory_balance_id=bal.id,
                            seller_id=bal.seller_id,
                            variant_id=bal.variant_id,
                            warehouse_id=bal.warehouse_id,
                            bin_id=bal.bin_id,
                            lot_id=bal.lot_id,
                            movement_type="reserve",
                            qty_on_hand_delta=0,
                            qty_reserved_delta=take,
                            balance_on_hand_after=bal.qty_on_hand,
                            balance_reserved_after=bal.qty_reserved,
                            reference_type="order",
                            reference_id=order.id,
                            reason=f"Stock reserved for checkout {order.order_number}",
                            performed_by=ctx.profile.id,
                        )
                    )

            self.db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=None,
                    to_status="pending_payment",
                    notes="Order created with atomic stock reservation.",
                    changed_by=ctx.profile.id,
                )
            )
            self.db.add(
                Payment(
                    order_id=order.id,
                    payment_provider=payload.payment_provider,
                    provider_order_id=f"mock_ord_{uuid.uuid4().hex[:12]}",
                    idempotency_key=f"pay_{order.id}",
                    amount=total_amount,
                    currency="INR",
                    status="initiated",
                )
            )

            # Clear cart items ONLY inside the final commit step once everything above succeeds
            self.carts.clear_cart_items(cart.id)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            concurrent_existing = self.orders.get_order_by_idempotency(ctx.profile.id, cleaned_key)
            if concurrent_existing is not None:
                return self._serialize_checkout_response(concurrent_existing)
            raise
        except Exception:
            self.db.rollback()
            raise

        created = self.orders.get_order(order.id)
        assert created is not None
        return self._serialize_checkout_response(created)

    def confirm_payment(
        self,
        ctx: AuthContext,
        order_id: uuid.UUID,
        payload: PaymentConfirmRequest,
    ) -> OrderDetailResponse:
        settings = get_settings()
        if not settings.simulated_payments_enabled:
            raise AppException(503, "SIMULATED_PAYMENTS_DISABLED", "Simulated payment confirmation is disabled.")

        try:
            order = self.orders.get_order(order_id, for_update=True, with_relations=True)
            if order is None:
                raise AppException(404, "ORDER_NOT_FOUND", "Order not found.")
            if order.customer_id != ctx.profile.id:
                raise AppException(403, "FORBIDDEN_ORDER_ACCESS", "You do not own this order.")

            payment = self.orders.get_payment_for_order(order.id, for_update=True)
            if payment is None:
                raise AppException(404, "PAYMENT_NOT_FOUND", "Payment record not found.")

            if payment.status == "captured" or order.payment_status == "paid":
                raise AppException(
                    409,
                    "DUPLICATE_PAYMENT_CONFIRMATION",
                    "Payment has already been confirmed for this order.",
                )
            if order.status != "pending_payment" or payment.status not in ("initiated", "pending"):
                raise AppException(
                    409,
                    "INVALID_PAYMENT_STATE",
                    f"Order in status '{order.status}' cannot accept payment confirmation.",
                )

            now = datetime.now(timezone.utc)
            reservations = self.orders.list_reservations_for_order(
                order.id, statuses=("active",), for_update=True
            )
            if not reservations:
                raise AppException(
                    409,
                    "RESERVATION_NOT_FOUND",
                    "No active stock reservations exist for this order.",
                )
            balances_by_id = self.orders.lock_balances_by_ids(
                r.inventory_balance_id for r in reservations
            )

            any_expired = any(
                (exp := _as_utc(r.expires_at)) is not None and exp < now for r in reservations
            )
            if any_expired:
                self._release_reservations(
                    reservations,
                    balances_by_id=balances_by_id,
                    order_id=order.id,
                    new_status="expired",
                    reason="Reservation TTL expired prior to payment confirmation.",
                    performed_by=ctx.profile.id,
                    now=now,
                )
                order.status = "payment_failed"
                order.payment_status = "failed"
                payment.status = "failed"
                payment.failure_reason = "Reservation TTL expired."
                for oi in order.items:
                    oi.fulfilment_status = "cancelled"
                self.db.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status="pending_payment",
                        to_status="payment_failed",
                        notes="Payment rejected because stock reservation expired.",
                        changed_by=ctx.profile.id,
                    )
                )
                self.db.commit()
                raise AppException(
                    409,
                    "RESERVATION_EXPIRED",
                    "Stock reservation expired before payment confirmation.",
                )

            if payload.outcome == "failed":
                reason = (payload.failure_reason or "Simulated payment cancelled or failed by customer.").strip()
                self._release_reservations(
                    reservations,
                    balances_by_id=balances_by_id,
                    order_id=order.id,
                    new_status="released",
                    reason=reason,
                    performed_by=ctx.profile.id,
                    now=now,
                )
                payment.status = "failed"
                payment.failure_reason = reason
                order.payment_status = "failed"
                order.status = "payment_failed"
                for oi in order.items:
                    oi.fulfilment_status = "cancelled"
                self.db.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status="pending_payment",
                        to_status="payment_failed",
                        notes=reason,
                        changed_by=ctx.profile.id,
                    )
                )
                self.db.commit()
            else:
                provider_pay_id = (
                    payload.provider_payment_id.strip()
                    if payload.provider_payment_id
                    else f"mock_pay_{uuid.uuid4().hex[:12]}"
                )
                payment.status = "captured"
                payment.payment_method = (payload.payment_method or "upi").strip()
                payment.provider_payment_id = provider_pay_id
                payment.paid_at = now
                order.payment_status = "paid"
                order.status = "confirmed"
                for oi in order.items:
                    oi.fulfilment_status = "allocated"

                by_warehouse: dict[uuid.UUID, list[StockReservation]] = defaultdict(list)
                for res in reservations:
                    res.status = "committed"
                    res.expires_at = None
                    bal = balances_by_id[res.inventory_balance_id]
                    by_warehouse[bal.warehouse_id].append(res)

                warehouses_map = self.orders.get_warehouses_map(by_warehouse.keys())
                for wh_id, res_list in by_warehouse.items():
                    wh = warehouses_map.get(wh_id)
                    wh_code = wh.code if wh else "WH"
                    pick_task = PickTask(
                        task_number=f"PCK-{wh_code}-{uuid.uuid4().hex[:6].upper()}",
                        order_id=order.id,
                        warehouse_id=wh_id,
                        status="queued",
                    )
                    for res in res_list:
                        bal = balances_by_id[res.inventory_balance_id]
                        pick_task.items.append(
                            PickTaskItem(
                                order_item_id=res.order_item_id,
                                stock_reservation_id=res.id,
                                bin_id=bal.bin_id,
                                lot_id=bal.lot_id,
                                qty_to_pick=res.quantity,
                                qty_picked=0,
                                status="pending",
                            )
                        )
                    self.db.add(pick_task)

                self.db.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status="pending_payment",
                        to_status="confirmed",
                        notes=f"Payment captured ({provider_pay_id}); warehouse pick task(s) queued.",
                        changed_by=ctx.profile.id,
                    )
                )
                self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        return self.get_order_detail(ctx, order_id)

    def cancel_order(
        self,
        ctx: AuthContext,
        order_id: uuid.UUID,
        payload: OrderCancelRequest,
    ) -> OrderDetailResponse:
        try:
            order = self.orders.get_order(order_id, for_update=True, with_relations=True)
            if order is None:
                raise AppException(404, "ORDER_NOT_FOUND", "Order not found.")
            if order.customer_id != ctx.profile.id:
                raise AppException(403, "FORBIDDEN_ORDER_ACCESS", "You do not own this order.")

            if order.status not in ("pending_payment", "confirmed", "processing"):
                raise AppException(
                    409,
                    "CANCELLATION_NOT_ALLOWED",
                    f"Order in status '{order.status}' cannot be cancelled.",
                )

            # Lock in strict canonical order: Order -> Payment -> PickTask -> Shipment -> StockReservation -> InventoryBalance
            payment = self.orders.get_payment_for_order(order.id, for_update=True)
            pick_tasks = self.orders.get_pick_tasks_for_order(order.id, for_update=True)
            shipments = self.orders.list_shipments_for_order(order.id, for_update=True)

            for shp in shipments:
                if shp.status in (
                    "dispatched",
                    "in_transit",
                    "out_for_delivery",
                    "delivered",
                    "delivery_failed",
                    "returned_to_origin",
                ):
                    raise AppException(
                        409,
                        "CANCELLATION_NOT_ALLOWED",
                        "Order cannot be cancelled after warehouse dispatch.",
                    )

            now = datetime.now(timezone.utc)
            reason = (payload.reason or "Cancelled by customer prior to dispatch.").strip()
            reservations = self.orders.list_reservations_for_order(
                order.id,
                statuses=("active", "committed", "picked"),
                for_update=True,
            )
            if reservations:
                balances_by_id = self.orders.lock_balances_by_ids(
                    r.inventory_balance_id for r in reservations
                )
                self._release_reservations(
                    reservations,
                    balances_by_id=balances_by_id,
                    order_id=order.id,
                    new_status="released",
                    reason=reason,
                    performed_by=ctx.profile.id,
                    now=now,
                )

            for pt in pick_tasks:
                if pt.status in ("queued", "assigned", "picking"):
                    pt.status = "cancelled"

            for shp in shipments:
                if shp.status in ("pending_pack", "packed", "ready_for_dispatch"):
                    shp.status = "cancelled"
                    shp.tracking_events.append(
                        ShipmentTrackingEvent(
                            status="cancelled",
                            description=reason,
                            event_time=now,
                            recorded_by=ctx.profile.id,
                        )
                    )

            prev_status = order.status
            order.status = "cancelled"
            order.cancelled_at = now
            order.cancellation_reason = reason
            for oi in order.items:
                oi.fulfilment_status = "cancelled"

            if payment is not None and payment.status in ("initiated", "pending"):
                payment.status = "failed"
                payment.failure_reason = reason
                order.payment_status = "failed"

            self.db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=prev_status,
                    to_status="cancelled",
                    notes=reason,
                    changed_by=ctx.profile.id,
                )
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        return self.get_order_detail(ctx, order_id)

    def list_orders(
        self,
        ctx: AuthContext,
        *,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[OrderSummaryResponse]:
        rows, total = self.orders.list_orders_for_customer(
            ctx.profile.id, status=status, page=page, page_size=page_size
        )
        items = [
            OrderSummaryResponse(
                id=ord_row.id,
                order_number=ord_row.order_number,
                status=ord_row.status,
                payment_status=ord_row.payment_status,
                subtotal_amount=ord_row.subtotal_amount,
                tax_amount=ord_row.tax_amount,
                shipping_amount=ord_row.shipping_amount,
                total_amount=ord_row.total_amount,
                currency=ord_row.currency,
                item_count=len(ord_row.items),
                total_quantity=sum(it.quantity for it in ord_row.items),
                placed_at=ord_row.placed_at,
                created_at=ord_row.created_at,
            )
            for ord_row in rows
        ]
        return PaginatedResponse.create(items=items, total=total, page=page, page_size=page_size)

    def get_order_detail(
        self,
        ctx: AuthContext,
        order_id: uuid.UUID,
    ) -> OrderDetailResponse:
        order = self.orders.get_order(order_id, with_relations=True)
        if order is None:
            raise AppException(404, "ORDER_NOT_FOUND", "Order not found.")
        if order.customer_id != ctx.profile.id:
            raise AppException(403, "FORBIDDEN_ORDER_ACCESS", "You do not own this order.")

        payment = self.orders.get_payment_for_order(order.id)
        history = self.orders.list_order_status_history(order.id)
        active_res = self.orders.list_reservations_for_order(order.id, statuses=("active",))
        res_expires = min((r.expires_at for r in active_res if r.expires_at is not None), default=None)

        wh_map = self.orders.get_warehouses_map(s.warehouse_id for s in order.shipments)
        lots_map = self.orders.get_lots_map(
            si.lot_id for s in order.shipments for si in s.items
        )
        oi_map = {oi.id: oi for oi in order.items}

        shipments_out: list[CustomerShipmentSummaryResponse] = []
        for shp in sorted(order.shipments, key=lambda s: s.created_at):
            wh = wh_map.get(shp.warehouse_id)
            shp_items = [
                ShipmentItemResponse(
                    id=si.id,
                    order_item_id=si.order_item_id,
                    sku_code=oi_map[si.order_item_id].sku_snapshot if si.order_item_id in oi_map else "UNKNOWN",
                    product_title=oi_map[si.order_item_id].product_title_snapshot if si.order_item_id in oi_map else "Product",
                    variant_label=oi_map[si.order_item_id].variant_label_snapshot if si.order_item_id in oi_map else "",
                    lot_id=si.lot_id,
                    lot_number=lots_map[si.lot_id].lot_number if si.lot_id in lots_map else "LOT",
                    quantity=si.quantity,
                )
                for si in shp.items
            ]
            events = [
                ShipmentTrackingEventResponse(
                    id=ev.id,
                    status=ev.status,
                    location=ev.location,
                    description=ev.description,
                    event_time=ev.event_time,
                )
                for ev in sorted(shp.tracking_events, key=lambda e: e.event_time)
            ]
            shipments_out.append(
                CustomerShipmentSummaryResponse(
                    id=shp.id,
                    shipment_number=shp.shipment_number,
                    warehouse_id=shp.warehouse_id,
                    warehouse_code=wh.code if wh else "WH",
                    warehouse_name=wh.name if wh else "Warehouse",
                    status=shp.status,
                    carrier_name=shp.carrier_name,
                    awb_tracking_number=shp.awb_tracking_number,
                    packed_at=shp.packed_at,
                    dispatched_at=shp.dispatched_at,
                    delivered_at=shp.delivered_at,
                    items=shp_items,
                    tracking_events=events,
                )
            )

        return OrderDetailResponse(
            id=order.id,
            order_number=order.order_number,
            customer_id=order.customer_id,
            status=order.status,
            payment_status=order.payment_status,
            subtotal_amount=order.subtotal_amount,
            tax_amount=order.tax_amount,
            shipping_amount=order.shipping_amount,
            discount_amount=order.discount_amount,
            total_amount=order.total_amount,
            currency=order.currency,
            shipping_address_snapshot=order.shipping_address_snapshot,
            placed_at=order.placed_at,
            cancelled_at=order.cancelled_at,
            cancellation_reason=order.cancellation_reason,
            reservation_expires_at=res_expires,
            created_at=order.created_at,
            payment=self._serialize_payment(payment),
            items=[
                OrderItemResponse(
                    id=oi.id,
                    listing_id=oi.listing_id,
                    variant_id=oi.variant_id,
                    seller_id=oi.seller_id,
                    product_title_snapshot=oi.product_title_snapshot,
                    variant_label_snapshot=oi.variant_label_snapshot,
                    sku_snapshot=oi.sku_snapshot,
                    seller_name_snapshot=oi.seller_name_snapshot,
                    quantity=oi.quantity,
                    unit_mrp_snapshot=oi.unit_mrp_snapshot,
                    unit_price_snapshot=oi.unit_price_snapshot,
                    gst_rate_snapshot=oi.gst_rate_snapshot,
                    tax_amount=oi.tax_amount,
                    line_total=oi.line_total,
                    fulfilment_status=oi.fulfilment_status,
                )
                for oi in order.items
            ],
            shipments=shipments_out,
            status_history=[
                OrderStatusHistoryResponse(
                    id=h.id,
                    from_status=h.from_status,
                    to_status=h.to_status,
                    notes=h.notes,
                    created_at=h.created_at,
                )
                for h in history
            ],
        )
