"""SQLAlchemy repository for checkout, orders, payments, reservations, picking, packing, and dispatch."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.catalog import CommissionRule
from app.models.orders import (
    Order,
    OrderItem,
    OrderStatusHistory,
    PickTask,
    PickTaskItem,
    Shipment,
    ShipmentItem,
    ShipmentTrackingEvent,
)
from app.models.finance import Payment
from app.models.users import UserProfile
from app.models.warehouse import (
    InventoryBalance,
    InventoryLot,
    InventoryMovement,
    StockReservation,
    Warehouse,
    WarehouseBin,
)


class OrderRepository:
    """Data-access layer for orders, stock allocations, payments, and warehouse fulfilment."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_order_by_idempotency(
        self,
        customer_id: uuid.UUID,
        idempotency_key: str,
    ) -> Order | None:
        return self.db.scalar(
            select(Order).where(
                Order.customer_id == customer_id,
                Order.idempotency_key == idempotency_key,
            )
        )

    def get_order(
        self,
        order_id: uuid.UUID,
        *,
        for_update: bool = False,
        with_relations: bool = False,
    ) -> Order | None:
        stmt = select(Order).where(Order.id == order_id)
        if with_relations:
            stmt = stmt.options(
                selectinload(Order.items),
                selectinload(Order.shipments).selectinload(Shipment.items),
                selectinload(Order.shipments).selectinload(Shipment.tracking_events),
            )
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def list_orders_for_customer(
        self,
        customer_id: uuid.UUID,
        *,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Order], int]:
        filters = [Order.customer_id == customer_id]
        if status:
            filters.append(Order.status == status)
        total = self.db.scalar(select(func.count(Order.id)).where(*filters)) or 0
        stmt = (
            select(Order)
            .options(selectinload(Order.items))
            .where(*filters)
            .order_by(Order.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.scalars(stmt).unique().all()), int(total)

    def list_order_status_history(self, order_id: uuid.UUID) -> list[OrderStatusHistory]:
        stmt = (
            select(OrderStatusHistory)
            .where(OrderStatusHistory.order_id == order_id)
            .order_by(OrderStatusHistory.created_at.asc())
        )
        return list(self.db.scalars(stmt).all())

    def get_payment_for_order(
        self,
        order_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Payment | None:
        stmt = (
            select(Payment)
            .where(Payment.order_id == order_id)
            .order_by(Payment.created_at.desc())
            .limit(1)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def list_reservations_for_order(
        self,
        order_id: uuid.UUID,
        *,
        statuses: tuple[str, ...] | None = None,
        for_update: bool = False,
    ) -> list[StockReservation]:
        stmt = select(StockReservation).where(StockReservation.order_id == order_id)
        if statuses:
            stmt = stmt.where(StockReservation.status.in_(statuses))
        stmt = stmt.order_by(StockReservation.inventory_balance_id.asc(), StockReservation.id.asc())
        if for_update:
            stmt = stmt.with_for_update()
        return list(self.db.scalars(stmt).all())

    def find_active_commission_rate(
        self,
        *,
        seller_id: uuid.UUID,
        category_id: uuid.UUID,
        default_rate: Decimal,
        now: datetime,
    ) -> Decimal:
        rules = list(
            self.db.scalars(
                select(CommissionRule).where(
                    CommissionRule.is_active.is_(True),
                    CommissionRule.effective_from <= now,
                    or_(CommissionRule.effective_to.is_(None), CommissionRule.effective_to > now),
                    or_(CommissionRule.seller_id == seller_id, CommissionRule.seller_id.is_(None)),
                    or_(CommissionRule.category_id == category_id, CommissionRule.category_id.is_(None)),
                )
            ).all()
        )
        best: tuple[int, Decimal] | None = None
        for rule in rules:
            if rule.seller_id == seller_id and rule.category_id == category_id:
                prio = 1
            elif rule.seller_id == seller_id and rule.category_id is None:
                prio = 2
            elif rule.seller_id is None and rule.category_id == category_id:
                prio = 3
            else:
                prio = 4
            if best is None or prio < best[0]:
                best = (prio, rule.commission_rate)
        return best[1] if best is not None else default_rate

    def find_eligible_balance_ids_for_pairs(
        self,
        *,
        seller_variant_pairs: Iterable[tuple[uuid.UUID, uuid.UUID]],
        warehouse_ids: Iterable[uuid.UUID],
    ) -> list[uuid.UUID]:
        pairs = list({(sid, vid) for sid, vid in seller_variant_pairs})
        w_ids = list({wid for wid in warehouse_ids})
        if not pairs or not w_ids:
            return []
        today = date.today()
        pair_clauses = [
            (InventoryBalance.seller_id == sid) & (InventoryBalance.variant_id == vid)
            for sid, vid in pairs
        ]
        stmt = (
            select(InventoryBalance.id)
            .join(Warehouse, Warehouse.id == InventoryBalance.warehouse_id)
            .join(WarehouseBin, WarehouseBin.id == InventoryBalance.bin_id)
            .join(InventoryLot, InventoryLot.id == InventoryBalance.lot_id)
            .where(
                or_(*pair_clauses),
                InventoryBalance.warehouse_id.in_(w_ids),
                Warehouse.is_active.is_(True),
                WarehouseBin.is_active.is_(True),
                WarehouseBin.is_pickable.is_(True),
                InventoryLot.qc_status == "passed",
                or_(InventoryLot.expiry_date.is_(None), InventoryLot.expiry_date >= today),
            )
            .order_by(InventoryBalance.id.asc())
        )
        return list(self.db.scalars(stmt).all())

    def lock_balances_by_ids(
        self,
        balance_ids: Iterable[uuid.UUID],
    ) -> dict[uuid.UUID, InventoryBalance]:
        ids = sorted({bid for bid in balance_ids})
        if not ids:
            return {}
        # Lock strictly InventoryBalance rows in deterministic ID order (PostgreSQL-safe, deadlock-free)
        rows = list(
            self.db.scalars(
                select(InventoryBalance)
                .where(InventoryBalance.id.in_(ids))
                .order_by(InventoryBalance.id.asc())
                .with_for_update()
            ).all()
        )
        return {row.id: row for row in rows}

    def find_expired_order_ids_for_balances(
        self,
        balance_ids: Iterable[uuid.UUID],
        *,
        now: datetime,
    ) -> list[uuid.UUID]:
        ids = list({bid for bid in balance_ids})
        if not ids:
            return []
        stmt = (
            select(StockReservation.order_id)
            .where(
                StockReservation.inventory_balance_id.in_(ids),
                StockReservation.status == "active",
                StockReservation.expires_at.is_not(None),
                StockReservation.expires_at < now,
            )
            .distinct()
            .order_by(StockReservation.order_id.asc())
        )
        return list(self.db.scalars(stmt).all())

    def get_pick_task_order_id(self, pick_task_id: uuid.UUID) -> uuid.UUID | None:
        return self.db.scalar(select(PickTask.order_id).where(PickTask.id == pick_task_id))

    def get_shipment_order_id(self, shipment_id: uuid.UUID) -> uuid.UUID | None:
        return self.db.scalar(select(Shipment.order_id).where(Shipment.id == shipment_id))

    def get_lots_map(self, lot_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, InventoryLot]:
        ids = list({lid for lid in lot_ids})
        if not ids:
            return {}
        rows = self.db.scalars(select(InventoryLot).where(InventoryLot.id.in_(ids))).all()
        return {row.id: row for row in rows}

    def get_bins_map(self, bin_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, WarehouseBin]:
        ids = list({bid for bid in bin_ids})
        if not ids:
            return {}
        rows = self.db.scalars(select(WarehouseBin).where(WarehouseBin.id.in_(ids))).all()
        return {row.id: row for row in rows}

    def get_warehouses_map(self, warehouse_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, Warehouse]:
        ids = list({wid for wid in warehouse_ids})
        if not ids:
            return {}
        rows = self.db.scalars(select(Warehouse).where(Warehouse.id.in_(ids))).all()
        return {row.id: row for row in rows}

    def get_users_map(self, user_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, UserProfile]:
        ids = list({uid for uid in user_ids if uid is not None})
        if not ids:
            return {}
        rows = self.db.scalars(select(UserProfile).where(UserProfile.id.in_(ids))).all()
        return {row.id: row for row in rows}

    def get_pick_tasks_for_order(
        self,
        order_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> list[PickTask]:
        stmt = (
            select(PickTask)
            .options(selectinload(PickTask.items))
            .where(PickTask.order_id == order_id)
            .order_by(PickTask.id.asc())
        )
        if for_update:
            stmt = stmt.with_for_update()
        return list(self.db.scalars(stmt).all())

    def get_pick_task(
        self,
        pick_task_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> PickTask | None:
        stmt = (
            select(PickTask)
            .options(selectinload(PickTask.items))
            .where(PickTask.id == pick_task_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def list_pick_tasks_for_warehouse(
        self,
        warehouse_id: uuid.UUID,
        *,
        status: str | None = None,
    ) -> list[PickTask]:
        stmt = (
            select(PickTask)
            .options(selectinload(PickTask.items))
            .where(PickTask.warehouse_id == warehouse_id)
        )
        if status:
            stmt = stmt.where(PickTask.status == status)
        stmt = stmt.order_by(PickTask.created_at.desc())
        return list(self.db.scalars(stmt).unique().all())

    def get_shipment(
        self,
        shipment_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Shipment | None:
        stmt = (
            select(Shipment)
            .options(
                selectinload(Shipment.items),
                selectinload(Shipment.tracking_events),
            )
            .where(Shipment.id == shipment_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def get_shipment_for_pick_task(self, pick_task_id: uuid.UUID) -> Shipment | None:
        return self.db.scalar(
            select(Shipment).where(Shipment.pick_task_id == pick_task_id).limit(1)
        )

    def list_shipments_for_warehouse(
        self,
        warehouse_id: uuid.UUID,
        *,
        status: str | None = None,
    ) -> list[Shipment]:
        stmt = (
            select(Shipment)
            .options(
                selectinload(Shipment.items),
                selectinload(Shipment.tracking_events),
            )
            .where(Shipment.warehouse_id == warehouse_id)
        )
        if status:
            stmt = stmt.where(Shipment.status == status)
        stmt = stmt.order_by(Shipment.created_at.desc())
        return list(self.db.scalars(stmt).unique().all())

    def list_shipments_for_order(
        self,
        order_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> list[Shipment]:
        stmt = (
            select(Shipment)
            .options(
                selectinload(Shipment.items),
                selectinload(Shipment.tracking_events),
            )
            .where(Shipment.order_id == order_id)
            .order_by(Shipment.id.asc())
        )
        if for_update:
            stmt = stmt.with_for_update()
        return list(self.db.scalars(stmt).unique().all())

    def get_order_items_map(self, order_item_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, OrderItem]:
        ids = list({oid for oid in order_item_ids})
        if not ids:
            return {}
        rows = self.db.scalars(select(OrderItem).where(OrderItem.id.in_(ids))).all()
        return {row.id: row for row in rows}

    def get_orders_map(self, order_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, Order]:
        ids = list({oid for oid in order_ids})
        if not ids:
            return {}
        rows = self.db.scalars(select(Order).where(Order.id.in_(ids))).all()
        return {row.id: row for row in rows}

    def list_reservations_by_ids(
        self,
        reservation_ids: Iterable[uuid.UUID],
        *,
        for_update: bool = False,
    ) -> list[StockReservation]:
        ids = list({rid for rid in reservation_ids})
        if not ids:
            return []
        stmt = select(StockReservation).where(StockReservation.id.in_(ids))
        if for_update:
            stmt = stmt.with_for_update()
        return list(self.db.scalars(stmt).all())

    def list_reservations_by_pick_task(
        self,
        pick_task_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> list[StockReservation]:
        stmt = (
            select(StockReservation)
            .join(PickTaskItem, PickTaskItem.stock_reservation_id == StockReservation.id)
            .where(PickTaskItem.pick_task_id == pick_task_id)
            .order_by(StockReservation.inventory_balance_id.asc(), StockReservation.id.asc())
        )
        if for_update:
            stmt = stmt.with_for_update()
        return list(self.db.scalars(stmt).all())

    def add_movement(self, movement: InventoryMovement) -> None:
        self.db.add(movement)
        self.db.flush()
