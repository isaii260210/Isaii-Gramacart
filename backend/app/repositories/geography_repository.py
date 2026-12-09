"""SQLAlchemy repository for geography (states, districts, pincodes, serviceability)."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.geography import District, Pincode, State, WarehouseServiceability


class GeographyRepository:
    """Data-access layer for Indian states, districts, pincodes, and warehouse routing."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_states(
        self,
        *,
        launch_active_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[State], int]:
        filters = []
        if launch_active_only:
            filters.append(State.is_launch_active.is_(True))

        total = self.db.scalar(select(func.count(State.id)).where(*filters)) or 0
        stmt = (
            select(State)
            .where(*filters)
            .order_by(State.is_launch_active.desc(), State.name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.scalars(stmt).all()), int(total)

    def list_districts(
        self,
        *,
        state_id: uuid.UUID | None = None,
        active_only: bool = True,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[District], int]:
        filters = []
        if state_id is not None:
            filters.append(District.state_id == state_id)
        if active_only:
            filters.append(District.is_active.is_(True))

        total = self.db.scalar(select(func.count(District.id)).where(*filters)) or 0
        stmt = (
            select(District)
            .where(*filters)
            .order_by(District.name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.scalars(stmt).all()), int(total)

    def get_pincode_by_id(self, pincode_id: uuid.UUID) -> Pincode | None:
        return self.db.get(Pincode, pincode_id)

    def get_pincode_by_code(self, code: str) -> Pincode | None:
        stmt = (
            select(Pincode)
            .options(joinedload(Pincode.district).joinedload(District.state))
            .where(Pincode.code == code)
        )
        return self.db.scalar(stmt)

    def get_primary_serviceability(self, district_id: uuid.UUID) -> WarehouseServiceability | None:
        stmt = (
            select(WarehouseServiceability)
            .options(joinedload(WarehouseServiceability.warehouse))
            .where(
                WarehouseServiceability.district_id == district_id,
                WarehouseServiceability.is_active.is_(True),
            )
            .order_by(WarehouseServiceability.priority.asc())
            .limit(1)
        )
        return self.db.scalar(stmt)

    def list_serviceable_entries(self, district_id: uuid.UUID) -> list[WarehouseServiceability]:
        stmt = (
            select(WarehouseServiceability)
            .options(joinedload(WarehouseServiceability.warehouse))
            .where(
                WarehouseServiceability.district_id == district_id,
                WarehouseServiceability.is_active.is_(True),
            )
            .order_by(WarehouseServiceability.priority.asc())
        )
        return [row for row in self.db.scalars(stmt).all() if row.warehouse.is_active]
