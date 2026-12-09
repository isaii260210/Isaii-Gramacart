"""Service layer for Phase 5 warehouse order queue, picking, packing, and dispatch."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.core.exceptions import AppException
from app.models.orders import (
    OrderStatusHistory,
    PickTask,
    Shipment,
    ShipmentItem,
    ShipmentTrackingEvent,
)
from app.models.warehouse import InventoryMovement
from app.repositories.inventory_repository import InventoryRepository
from app.repositories.order_repository import OrderRepository
from app.schemas.orders import (
    CompletePickRequest,
    DispatchShipmentRequest,
    PackShipmentRequest,
    PickTaskItemResponse,
    PickTaskResponse,
    ShipmentItemResponse,
    ShipmentTrackingEventResponse,
    WarehouseOrderSummaryResponse,
    WarehouseShipmentResponse,
)


class FulfilmentService:
    """Handles warehouse-scoped order picking, packing, and atomic stock deduction on dispatch."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.orders = OrderRepository(db)
        self.inventory = InventoryRepository(db)

    def _ensure_warehouse(self, warehouse_id: uuid.UUID):
        wh = self.inventory.get_warehouse(warehouse_id)
        if wh is None:
            raise AppException(404, "WAREHOUSE_NOT_FOUND", "Warehouse not found.")
        return wh

    def _serialize_pick_tasks(self, tasks: list[PickTask]) -> list[PickTaskResponse]:
        if not tasks:
            return []
        orders_map = self.orders.get_orders_map(t.order_id for t in tasks)
        oi_map = self.orders.get_order_items_map(
            it.order_item_id for t in tasks for it in t.items
        )
        bins_map = self.orders.get_bins_map(it.bin_id for t in tasks for it in t.items)
        lots_map = self.orders.get_lots_map(it.lot_id for t in tasks for it in t.items)
        users_map = self.orders.get_users_map(t.assigned_to for t in tasks if t.assigned_to)

        result: list[PickTaskResponse] = []
        for t in tasks:
            ord_row = orders_map.get(t.order_id)
            actor = users_map.get(t.assigned_to) if t.assigned_to else None
            items_out = [
                PickTaskItemResponse(
                    id=it.id,
                    order_item_id=it.order_item_id,
                    stock_reservation_id=it.stock_reservation_id,
                    sku_code=oi_map[it.order_item_id].sku_snapshot if it.order_item_id in oi_map else "UNKNOWN",
                    product_title=oi_map[it.order_item_id].product_title_snapshot if it.order_item_id in oi_map else "Product",
                    variant_label=oi_map[it.order_item_id].variant_label_snapshot if it.order_item_id in oi_map else "",
                    bin_id=it.bin_id,
                    bin_code=bins_map[it.bin_id].bin_code if it.bin_id in bins_map else "BIN",
                    lot_id=it.lot_id,
                    lot_number=lots_map[it.lot_id].lot_number if it.lot_id in lots_map else "LOT",
                    qty_to_pick=it.qty_to_pick,
                    qty_picked=it.qty_picked,
                    status=it.status,
                    picked_at=it.picked_at,
                )
                for it in t.items
            ]
            result.append(
                PickTaskResponse(
                    id=t.id,
                    task_number=t.task_number,
                    order_id=t.order_id,
                    order_number=ord_row.order_number if ord_row else "ORDER",
                    order_status=ord_row.status if ord_row else "unknown",
                    warehouse_id=t.warehouse_id,
                    assigned_to=t.assigned_to,
                    assigned_to_name=actor.full_name if actor else None,
                    status=t.status,
                    started_at=t.started_at,
                    completed_at=t.completed_at,
                    created_at=t.created_at,
                    items=items_out,
                )
            )
        return result

    def _serialize_shipments(self, shipments: list[Shipment]) -> list[WarehouseShipmentResponse]:
        if not shipments:
            return []
        orders_map = self.orders.get_orders_map(s.order_id for s in shipments)
        oi_map = self.orders.get_order_items_map(
            si.order_item_id for s in shipments for si in s.items
        )
        lots_map = self.orders.get_lots_map(si.lot_id for s in shipments for si in s.items)

        out: list[WarehouseShipmentResponse] = []
        for s in shipments:
            ord_row = orders_map.get(s.order_id)
            snap = ord_row.shipping_address_snapshot if ord_row else {}
            out.append(
                WarehouseShipmentResponse(
                    id=s.id,
                    shipment_number=s.shipment_number,
                    order_id=s.order_id,
                    order_number=ord_row.order_number if ord_row else "ORDER",
                    order_status=ord_row.status if ord_row else "unknown",
                    warehouse_id=s.warehouse_id,
                    pick_task_id=s.pick_task_id,
                    status=s.status,
                    recipient_name=snap.get("recipient_name"),
                    delivery_city=snap.get("city_or_village"),
                    delivery_pincode=snap.get("pincode"),
                    carrier_name=s.carrier_name,
                    awb_tracking_number=s.awb_tracking_number,
                    package_weight_grams=s.package_weight_grams,
                    package_dimensions_cm=s.package_dimensions_cm,
                    packed_at=s.packed_at,
                    dispatched_at=s.dispatched_at,
                    created_at=s.created_at,
                    items=[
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
                        for si in s.items
                    ],
                    tracking_events=[
                        ShipmentTrackingEventResponse(
                            id=ev.id,
                            status=ev.status,
                            location=ev.location,
                            description=ev.description,
                            event_time=ev.event_time,
                        )
                        for ev in sorted(s.tracking_events, key=lambda e: e.event_time)
                    ],
                )
            )
        return out

    def list_warehouse_orders(self, warehouse_id: uuid.UUID) -> list[WarehouseOrderSummaryResponse]:
        self._ensure_warehouse(warehouse_id)
        tasks = self.orders.list_pick_tasks_for_warehouse(warehouse_id)
        if not tasks:
            return []
        orders_map = self.orders.get_orders_map(t.order_id for t in tasks)
        users_map = self.orders.get_users_map(t.assigned_to for t in tasks if t.assigned_to)
        shipments = self.orders.list_shipments_for_warehouse(warehouse_id)
        shp_by_task = {s.pick_task_id: s for s in shipments if s.pick_task_id is not None}

        result: list[WarehouseOrderSummaryResponse] = []
        for t in tasks:
            ord_row = orders_map.get(t.order_id)
            if ord_row is None:
                continue
            snap = ord_row.shipping_address_snapshot or {}
            actor = users_map.get(t.assigned_to) if t.assigned_to else None
            shp = shp_by_task.get(t.id)
            result.append(
                WarehouseOrderSummaryResponse(
                    order_id=ord_row.id,
                    order_number=ord_row.order_number,
                    order_status=ord_row.status,
                    payment_status=ord_row.payment_status,
                    recipient_name=snap.get("recipient_name"),
                    delivery_city=snap.get("city_or_village"),
                    delivery_pincode=snap.get("pincode"),
                    placed_at=ord_row.placed_at,
                    pick_task_id=t.id,
                    pick_task_number=t.task_number,
                    pick_status=t.status,
                    assigned_to_name=actor.full_name if actor else None,
                    total_qty_to_pick=sum(it.qty_to_pick for it in t.items),
                    total_qty_picked=sum(it.qty_picked for it in t.items),
                    shipment_id=shp.id if shp else None,
                    shipment_number=shp.shipment_number if shp else None,
                    shipment_status=shp.status if shp else None,
                    awb_tracking_number=shp.awb_tracking_number if shp else None,
                )
            )
        return result

    def list_pick_tasks(
        self,
        warehouse_id: uuid.UUID,
        *,
        status: str | None = None,
    ) -> list[PickTaskResponse]:
        self._ensure_warehouse(warehouse_id)
        return self._serialize_pick_tasks(
            self.orders.list_pick_tasks_for_warehouse(warehouse_id, status=status)
        )

    def claim_pick_task(
        self,
        ctx: AuthContext,
        warehouse_id: uuid.UUID,
        pick_task_id: uuid.UUID,
    ) -> PickTaskResponse:
        self._ensure_warehouse(warehouse_id)
        try:
            order_id = self.orders.get_pick_task_order_id(pick_task_id)
            if order_id is None:
                raise AppException(404, "PICK_TASK_NOT_FOUND", "Pick task not found.")

            # Canonical lock order: Order -> PickTask
            order = self.orders.get_order(order_id, for_update=True, with_relations=True)
            task = self.orders.get_pick_task(pick_task_id, for_update=True)
            if task is None:
                raise AppException(404, "PICK_TASK_NOT_FOUND", "Pick task not found.")
            if task.warehouse_id != warehouse_id:
                raise AppException(
                    403,
                    "WAREHOUSE_MISMATCH",
                    "Pick task does not belong to this warehouse.",
                )
            if task.status not in ("queued", "assigned"):
                raise AppException(
                    409,
                    "INVALID_PICK_STATE",
                    f"Pick task in status '{task.status}' cannot be accepted.",
                )
            if order is None or order.status in ("cancelled", "payment_failed"):
                raise AppException(409, "ORDER_NOT_FULFILLABLE", "Associated order is no longer active.")

            now = datetime.now(timezone.utc)
            task.status = "picking"
            task.assigned_to = ctx.profile.id
            task.started_at = task.started_at or now

            if order.status == "confirmed":
                order.status = "processing"
                self.db.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status="confirmed",
                        to_status="processing",
                        notes=f"Warehouse picking started ({task.task_number}).",
                        changed_by=ctx.profile.id,
                    )
                )

            task_oi_ids = {it.order_item_id for it in task.items}
            for oi in order.items:
                if oi.id in task_oi_ids and oi.fulfilment_status in ("pending", "allocated"):
                    oi.fulfilment_status = "picking"

            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        refreshed = self.orders.get_pick_task(pick_task_id)
        assert refreshed is not None
        return self._serialize_pick_tasks([refreshed])[0]

    def complete_pick_task(
        self,
        ctx: AuthContext,
        warehouse_id: uuid.UUID,
        pick_task_id: uuid.UUID,
        payload: CompletePickRequest | None = None,
    ) -> WarehouseShipmentResponse:
        wh = self._ensure_warehouse(warehouse_id)
        try:
            order_id = self.orders.get_pick_task_order_id(pick_task_id)
            if order_id is None:
                raise AppException(404, "PICK_TASK_NOT_FOUND", "Pick task not found.")

            # Canonical lock order: Order -> PickTask -> StockReservation
            order = self.orders.get_order(order_id, for_update=True, with_relations=True)
            task = self.orders.get_pick_task(pick_task_id, for_update=True)
            if task is None:
                raise AppException(404, "PICK_TASK_NOT_FOUND", "Pick task not found.")
            if task.warehouse_id != warehouse_id:
                raise AppException(
                    403,
                    "WAREHOUSE_MISMATCH",
                    "Pick task does not belong to this warehouse.",
                )
            if task.status == "picked":
                raise AppException(409, "DUPLICATE_PICK_COMPLETION", "Pick task has already been completed.")
            if task.status not in ("assigned", "picking"):
                raise AppException(
                    409,
                    "PICK_TASK_NOT_CLAIMED",
                    "Accept/claim the pick task before confirming picked quantities.",
                )
            if order is None or order.status in ("cancelled", "payment_failed"):
                raise AppException(409, "ORDER_NOT_FULFILLABLE", "Associated order is no longer active.")

            items_by_id = {it.id: it for it in task.items}
            qty_overrides: dict[uuid.UUID, int] = {}
            if payload and payload.items:
                for inp in payload.items:
                    if inp.pick_task_item_id not in items_by_id:
                        raise AppException(422, "INVALID_PICK_ITEM", "Unknown pick_task_item_id in request.")
                    qty_overrides[inp.pick_task_item_id] = inp.qty_picked
                if set(qty_overrides.keys()) != set(items_by_id.keys()):
                    raise AppException(422, "INCOMPLETE_PICK_ITEMS", "All pick lines must be confirmed together.")

            now = datetime.now(timezone.utc)
            reservations = self.orders.list_reservations_by_ids(
                (it.stock_reservation_id for it in task.items), for_update=True
            )
            res_by_id = {r.id: r for r in reservations}

            lot_qty_by_item_lot: dict[tuple[uuid.UUID, uuid.UUID], int] = defaultdict(int)
            for it in task.items:
                picked_qty = qty_overrides.get(it.id, it.qty_to_pick)
                if picked_qty != it.qty_to_pick:
                    raise AppException(
                        422,
                        "PARTIAL_PICK_NOT_SUPPORTED",
                        f"Picked quantity ({picked_qty}) must match allocated quantity ({it.qty_to_pick}).",
                    )
                it.qty_picked = picked_qty
                it.status = "picked"
                it.picked_at = now
                res = res_by_id.get(it.stock_reservation_id)
                if res is not None:
                    if res.status != "committed":
                        raise AppException(409, "INVALID_RESERVATION_STATE", "Reservation must be committed.")
                    res.status = "picked"
                lot_qty_by_item_lot[(it.order_item_id, it.lot_id)] += picked_qty

            task.status = "picked"
            task.completed_at = now
            task.assigned_to = task.assigned_to or ctx.profile.id

            if order.status == "confirmed":
                order.status = "processing"
                self.db.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status="confirmed",
                        to_status="processing",
                        notes=f"Pick task {task.task_number} completed.",
                        changed_by=ctx.profile.id,
                    )
                )

            existing_shp = self.orders.get_shipment_for_pick_task(task.id)
            if existing_shp is not None:
                raise AppException(409, "SHIPMENT_ALREADY_CREATED", "Shipment already exists for pick task.")

            shipment = Shipment(
                shipment_number=f"SHP-{wh.code}-{uuid.uuid4().hex[:6].upper()}",
                order_id=order.id,
                warehouse_id=warehouse_id,
                pick_task_id=task.id,
                status="pending_pack",
            )
            for (order_item_id, lot_id), qty in lot_qty_by_item_lot.items():
                shipment.items.append(
                    ShipmentItem(
                        order_item_id=order_item_id,
                        lot_id=lot_id,
                        quantity=qty,
                    )
                )
            shipment.tracking_events.append(
                ShipmentTrackingEvent(
                    status="pending_pack",
                    location=wh.city,
                    description=f"Items picked ({task.task_number}) and staged at packing bay.",
                    event_time=now,
                    recorded_by=ctx.profile.id,
                )
            )
            self.db.add(shipment)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        created = self.orders.get_shipment(shipment.id)
        assert created is not None
        return self._serialize_shipments([created])[0]

    def list_shipments(
        self,
        warehouse_id: uuid.UUID,
        *,
        status: str | None = None,
    ) -> list[WarehouseShipmentResponse]:
        self._ensure_warehouse(warehouse_id)
        return self._serialize_shipments(
            self.orders.list_shipments_for_warehouse(warehouse_id, status=status)
        )

    def pack_shipment(
        self,
        ctx: AuthContext,
        warehouse_id: uuid.UUID,
        shipment_id: uuid.UUID,
        payload: PackShipmentRequest,
    ) -> WarehouseShipmentResponse:
        wh = self._ensure_warehouse(warehouse_id)
        try:
            order_id = self.orders.get_shipment_order_id(shipment_id)
            if order_id is None:
                raise AppException(404, "SHIPMENT_NOT_FOUND", "Shipment not found.")

            # Canonical lock order: Order -> Shipment
            order = self.orders.get_order(order_id, for_update=True, with_relations=True)
            shipment = self.orders.get_shipment(shipment_id, for_update=True)
            if shipment is None:
                raise AppException(404, "SHIPMENT_NOT_FOUND", "Shipment not found.")
            if shipment.warehouse_id != warehouse_id:
                raise AppException(
                    403,
                    "WAREHOUSE_MISMATCH",
                    "Shipment does not belong to this warehouse.",
                )
            if shipment.status != "pending_pack":
                raise AppException(
                    409,
                    "INVALID_SHIPMENT_STATE",
                    f"Shipment in status '{shipment.status}' cannot be packed.",
                )
            if order is None or order.status in ("cancelled", "payment_failed"):
                raise AppException(409, "ORDER_NOT_FULFILLABLE", "Associated order is cancelled.")

            now = datetime.now(timezone.utc)
            shipment.status = "packed"
            shipment.package_weight_grams = payload.package_weight_grams
            shipment.package_dimensions_cm = (
                payload.package_dimensions_cm.strip() if payload.package_dimensions_cm else None
            )
            shipment.packed_by = ctx.profile.id
            shipment.packed_at = now
            shipment.tracking_events.append(
                ShipmentTrackingEvent(
                    status="packed",
                    location=wh.city,
                    description=f"Parcel weighed ({payload.package_weight_grams}g) and sealed.",
                    event_time=now,
                    recorded_by=ctx.profile.id,
                )
            )

            shp_oi_ids = {si.order_item_id for si in shipment.items}
            for oi in order.items:
                if oi.id in shp_oi_ids and oi.fulfilment_status in ("allocated", "picking"):
                    oi.fulfilment_status = "packed"

            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        refreshed = self.orders.get_shipment(shipment_id)
        assert refreshed is not None
        return self._serialize_shipments([refreshed])[0]

    def dispatch_shipment(
        self,
        ctx: AuthContext,
        warehouse_id: uuid.UUID,
        shipment_id: uuid.UUID,
        payload: DispatchShipmentRequest,
    ) -> WarehouseShipmentResponse:
        wh = self._ensure_warehouse(warehouse_id)
        try:
            order_id = self.orders.get_shipment_order_id(shipment_id)
            if order_id is None:
                raise AppException(404, "SHIPMENT_NOT_FOUND", "Shipment not found.")

            # Canonical lock order: Order -> PickTask -> Shipment -> StockReservation -> InventoryBalance
            order = self.orders.get_order(order_id, for_update=True, with_relations=True)
            all_pick_tasks = self.orders.get_pick_tasks_for_order(order_id, for_update=True)
            all_shipments = self.orders.list_shipments_for_order(order_id, for_update=True)
            shipment = next((s for s in all_shipments if s.id == shipment_id), None)
            if shipment is None:
                raise AppException(404, "SHIPMENT_NOT_FOUND", "Shipment not found.")
            if shipment.warehouse_id != warehouse_id:
                raise AppException(
                    403,
                    "WAREHOUSE_MISMATCH",
                    "Shipment does not belong to this warehouse.",
                )
            if shipment.status not in ("packed", "ready_for_dispatch"):
                raise AppException(
                    409,
                    "INVALID_SHIPMENT_STATE",
                    f"Shipment must be packed before dispatch (current status: '{shipment.status}').",
                )
            if order is None or order.status in ("cancelled", "payment_failed"):
                raise AppException(409, "ORDER_NOT_FULFILLABLE", "Associated order is cancelled.")
            if shipment.pick_task_id is None:
                raise AppException(409, "PICK_TASK_MISSING", "Shipment has no linked pick task.")

            reservations = self.orders.list_reservations_by_pick_task(
                shipment.pick_task_id, for_update=True
            )
            if not reservations:
                raise AppException(409, "RESERVATION_NOT_FOUND", "No reservations linked to shipment.")
            balances_by_id = self.orders.lock_balances_by_ids(
                r.inventory_balance_id for r in reservations
            )

            now = datetime.now(timezone.utc)
            carrier = payload.carrier_name.strip()
            awb = payload.awb_tracking_number.strip()

            for res in reservations:
                if res.status != "picked":
                    raise AppException(
                        409,
                        "INVALID_RESERVATION_STATE",
                        f"Reservation must be in 'picked' state before dispatch (found '{res.status}').",
                    )
                bal = balances_by_id.get(res.inventory_balance_id)
                if bal is None or bal.qty_on_hand < res.quantity or bal.qty_reserved < res.quantity:
                    raise AppException(
                        409,
                        "INVENTORY_INCONSISTENCY",
                        "On-hand or reserved stock is insufficient for dispatch deduction.",
                    )
                bal.qty_on_hand -= res.quantity
                bal.qty_reserved -= res.quantity
                self.orders.add_movement(
                    InventoryMovement(
                        inventory_balance_id=bal.id,
                        seller_id=bal.seller_id,
                        variant_id=bal.variant_id,
                        warehouse_id=bal.warehouse_id,
                        bin_id=bal.bin_id,
                        lot_id=bal.lot_id,
                        movement_type="pick_dispatch",
                        qty_on_hand_delta=-res.quantity,
                        qty_reserved_delta=-res.quantity,
                        balance_on_hand_after=bal.qty_on_hand,
                        balance_reserved_after=bal.qty_reserved,
                        reference_type="shipment",
                        reference_id=shipment.id,
                        reason=f"Dispatched {shipment.shipment_number} via {carrier} ({awb})",
                        performed_by=ctx.profile.id,
                    )
                )

            shipment.status = "dispatched"
            shipment.carrier_name = carrier
            shipment.awb_tracking_number = awb
            shipment.dispatched_by = ctx.profile.id
            shipment.dispatched_at = now
            shipment.tracking_events.append(
                ShipmentTrackingEvent(
                    status="dispatched",
                    location=wh.city,
                    description=f"Handed over to {carrier} • AWB {awb}.",
                    event_time=now,
                    recorded_by=ctx.profile.id,
                )
            )

            # All pick tasks & shipments for this order were already locked above
            shp_by_task = {s.pick_task_id: s for s in all_shipments if s.pick_task_id}

            dispatched_statuses = {"dispatched", "in_transit", "out_for_delivery", "delivered"}
            all_tasks_dispatched = all(
                (t.id in shp_by_task) and (shp_by_task[t.id].status in dispatched_statuses or shp_by_task[t.id].id == shipment.id)
                for t in all_pick_tasks
                if t.status != "cancelled"
            )

            # Determine per-order_item shipped state
            dispatched_oi_pending_elsewhere: set[uuid.UUID] = set()
            for t in all_pick_tasks:
                shp = shp_by_task.get(t.id)
                is_disp = (shp is not None) and (
                    shp.status in dispatched_statuses or shp.id == shipment.id
                )
                if not is_disp and t.status != "cancelled":
                    for pt_item in t.items:
                        dispatched_oi_pending_elsewhere.add(pt_item.order_item_id)

            shp_oi_ids = {si.order_item_id for si in shipment.items}
            for oi in order.items:
                if oi.id in shp_oi_ids and oi.id not in dispatched_oi_pending_elsewhere:
                    oi.fulfilment_status = "shipped"

            prev_order_status = order.status
            next_order_status = "shipped" if all_tasks_dispatched else "partially_shipped"
            order.status = next_order_status
            self.db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=prev_order_status,
                    to_status=next_order_status,
                    notes=f"Shipment {shipment.shipment_number} dispatched ({carrier}: {awb}).",
                    changed_by=ctx.profile.id,
                )
            )

            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        refreshed = self.orders.get_shipment(shipment_id)
        assert refreshed is not None
        return self._serialize_shipments([refreshed])[0]
