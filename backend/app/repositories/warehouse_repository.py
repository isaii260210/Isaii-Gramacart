"""SQLAlchemy repository for warehouses and warehouse zones."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.warehouse import Warehouse, WarehouseZone


class WarehouseRepository:
    """Data-access layer for warehouse operations and staff-scoped zone reads."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_warehouse(self, warehouse_id: uuid.UUID) -> Warehouse | None:
        return self.db.get(Warehouse, warehouse_id)

    def list_by_ids(self, warehouse_ids: Iterable[uuid.UUID]) -> list[Warehouse]:
        ids = list(warehouse_ids)
        if not ids:
            return []
        stmt = (
            select(Warehouse)
            .where(Warehouse.id.in_(ids), Warehouse.is_active.is_(True))
            .order_by(Warehouse.code.asc())
        )
        return list(self.db.scalars(stmt).all())

    def list_all(self) -> list[Warehouse]:
        stmt = select(Warehouse).order_by(Warehouse.code.asc())
        return list(self.db.scalars(stmt).all())

    def list_zones(self, warehouse_id: uuid.UUID) -> list[WarehouseZone]:
        stmt = (
            select(WarehouseZone)
            .where(WarehouseZone.warehouse_id == warehouse_id)
            .order_by(WarehouseZone.code.asc())
        )
        return list(self.db.scalars(stmt).all())
