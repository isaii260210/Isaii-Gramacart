"""SQLAlchemy repository for inbound ASNs, bins, traceable lots, balances, and movements."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.catalog import CatalogProduct, ProductVariant
from app.models.sellers import Seller
from app.models.users import UserProfile
from app.models.warehouse import (
    InboundShipment,
    InboundShipmentItem,
    InventoryBalance,
    InventoryLot,
    InventoryMovement,
    Warehouse,
    WarehouseBin,
    WarehouseZone,
)


class InventoryRepository:
    """Data-access layer for Phase 4 inbound receiving, warehouse stock, and ledger records."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_active_warehouses(self) -> list[Warehouse]:
        stmt = (
            select(Warehouse)
            .where(Warehouse.is_active.is_(True))
            .order_by(Warehouse.code.asc())
        )
        return list(self.db.scalars(stmt).all())

    def get_warehouse(self, warehouse_id: uuid.UUID) -> Warehouse | None:
        return self.db.get(Warehouse, warehouse_id)

    def get_zone_for_warehouse(
        self,
        zone_id: uuid.UUID,
        warehouse_id: uuid.UUID,
    ) -> WarehouseZone | None:
        return self.db.scalar(
            select(WarehouseZone).where(
                WarehouseZone.id == zone_id,
                WarehouseZone.warehouse_id == warehouse_id,
            )
        )

    def get_bin(self, bin_id: uuid.UUID) -> WarehouseBin | None:
        return self.db.scalar(
            select(WarehouseBin)
            .options(joinedload(WarehouseBin.zone))
            .where(WarehouseBin.id == bin_id)
        )

    def get_bin_by_code(self, warehouse_id: uuid.UUID, bin_code: str) -> WarehouseBin | None:
        return self.db.scalar(
            select(WarehouseBin).where(
                WarehouseBin.warehouse_id == warehouse_id,
                WarehouseBin.bin_code == bin_code,
            )
        )

    def list_bins(
        self,
        warehouse_id: uuid.UUID,
        *,
        zone_id: uuid.UUID | None = None,
        is_pickable: bool | None = None,
        active_only: bool = False,
    ) -> list[WarehouseBin]:
        stmt = (
            select(WarehouseBin)
            .options(joinedload(WarehouseBin.zone))
            .where(WarehouseBin.warehouse_id == warehouse_id)
        )
        if zone_id is not None:
            stmt = stmt.where(WarehouseBin.zone_id == zone_id)
        if is_pickable is not None:
            stmt = stmt.where(WarehouseBin.is_pickable.is_(is_pickable))
        if active_only:
            stmt = stmt.where(WarehouseBin.is_active.is_(True))
        stmt = stmt.order_by(WarehouseBin.bin_code.asc())
        return list(self.db.scalars(stmt).all())

    def find_preferred_quarantine_bin(self, warehouse_id: uuid.UUID) -> WarehouseBin | None:
        stmt = (
            select(WarehouseBin)
            .join(WarehouseZone, WarehouseZone.id == WarehouseBin.zone_id)
            .where(
                WarehouseBin.warehouse_id == warehouse_id,
                WarehouseBin.is_active.is_(True),
                WarehouseZone.is_active.is_(True),
                WarehouseZone.zone_type == "quarantine",
            )
            .order_by(WarehouseBin.is_pickable.asc(), WarehouseBin.bin_code.asc())
            .limit(1)
        )
        return self.db.scalar(stmt)

    def create_bin(self, bin_obj: WarehouseBin) -> WarehouseBin:
        self.db.add(bin_obj)
        self.db.flush()
        return bin_obj

    def get_variants_map(self, variant_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, ProductVariant]:
        ids = list({vid for vid in variant_ids})
        if not ids:
            return {}
        rows = self.db.scalars(
            select(ProductVariant)
            .options(joinedload(ProductVariant.product))
            .where(ProductVariant.id.in_(ids))
        ).all()
        return {row.id: row for row in rows}

    def create_inbound_shipment(self, shipment: InboundShipment) -> InboundShipment:
        self.db.add(shipment)
        self.db.flush()
        return shipment

    def get_inbound_shipment(
        self,
        inbound_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> InboundShipment | None:
        stmt = (
            select(InboundShipment)
            .options(selectinload(InboundShipment.items))
            .where(InboundShipment.id == inbound_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def list_inbound_shipments_for_seller(self, seller_id: uuid.UUID) -> list[InboundShipment]:
        stmt = (
            select(InboundShipment)
            .options(selectinload(InboundShipment.items))
            .where(InboundShipment.seller_id == seller_id)
            .order_by(InboundShipment.created_at.desc())
        )
        return list(self.db.scalars(stmt).unique().all())

    def list_inbound_shipments_for_warehouse(
        self,
        warehouse_id: uuid.UUID,
        *,
        status: str | None = None,
        include_draft: bool = False,
    ) -> list[InboundShipment]:
        stmt = (
            select(InboundShipment)
            .options(selectinload(InboundShipment.items))
            .where(InboundShipment.warehouse_id == warehouse_id)
        )
        if status:
            stmt = stmt.where(InboundShipment.status == status)
        elif not include_draft:
            stmt = stmt.where(InboundShipment.status != "draft")
        stmt = stmt.order_by(InboundShipment.created_at.desc())
        return list(self.db.scalars(stmt).unique().all())

    def has_inbound_receipt_movements(self, inbound_id: uuid.UUID) -> bool:
        existing = self.db.scalar(
            select(InventoryMovement.id)
            .where(
                InventoryMovement.reference_type == "inbound_shipment",
                InventoryMovement.reference_id == inbound_id,
            )
            .limit(1)
        )
        return existing is not None

    def get_sellers_map(self, seller_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, Seller]:
        ids = list({sid for sid in seller_ids})
        if not ids:
            return {}
        rows = self.db.scalars(select(Seller).where(Seller.id.in_(ids))).all()
        return {row.id: row for row in rows}

    def get_warehouses_map(self, warehouse_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, Warehouse]:
        ids = list({wid for wid in warehouse_ids})
        if not ids:
            return {}
        rows = self.db.scalars(select(Warehouse).where(Warehouse.id.in_(ids))).all()
        return {row.id: row for row in rows}

    def get_lot_by_number(self, lot_number: str) -> InventoryLot | None:
        return self.db.scalar(select(InventoryLot).where(InventoryLot.lot_number == lot_number))

    def create_lot(self, lot: InventoryLot) -> InventoryLot:
        self.db.add(lot)
        self.db.flush()
        return lot

    def get_balance_by_id(
        self,
        balance_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> InventoryBalance | None:
        stmt = select(InventoryBalance).where(InventoryBalance.id == balance_id)
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def get_balance_by_key(
        self,
        *,
        seller_id: uuid.UUID,
        variant_id: uuid.UUID,
        warehouse_id: uuid.UUID,
        bin_id: uuid.UUID,
        lot_id: uuid.UUID,
        for_update: bool = False,
    ) -> InventoryBalance | None:
        stmt = select(InventoryBalance).where(
            InventoryBalance.seller_id == seller_id,
            InventoryBalance.variant_id == variant_id,
            InventoryBalance.warehouse_id == warehouse_id,
            InventoryBalance.bin_id == bin_id,
            InventoryBalance.lot_id == lot_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def create_balance(self, balance: InventoryBalance) -> InventoryBalance:
        self.db.add(balance)
        self.db.flush()
        return balance

    def add_movement(self, movement: InventoryMovement) -> InventoryMovement:
        self.db.add(movement)
        self.db.flush()
        return movement

    def list_balances_with_details(
        self,
        *,
        warehouse_id: uuid.UUID | None = None,
        seller_id: uuid.UUID | None = None,
        variant_id: uuid.UUID | None = None,
        bin_id: uuid.UUID | None = None,
        qc_status: str | None = None,
        q: str | None = None,
    ) -> list[
        tuple[
            InventoryBalance,
            Seller,
            ProductVariant,
            CatalogProduct,
            Warehouse,
            WarehouseBin,
            WarehouseZone,
            InventoryLot,
        ]
    ]:
        stmt = (
            select(
                InventoryBalance,
                Seller,
                ProductVariant,
                CatalogProduct,
                Warehouse,
                WarehouseBin,
                WarehouseZone,
                InventoryLot,
            )
            .join(Seller, Seller.id == InventoryBalance.seller_id)
            .join(ProductVariant, ProductVariant.id == InventoryBalance.variant_id)
            .join(CatalogProduct, CatalogProduct.id == ProductVariant.catalog_product_id)
            .join(Warehouse, Warehouse.id == InventoryBalance.warehouse_id)
            .join(WarehouseBin, WarehouseBin.id == InventoryBalance.bin_id)
            .join(WarehouseZone, WarehouseZone.id == WarehouseBin.zone_id)
            .join(InventoryLot, InventoryLot.id == InventoryBalance.lot_id)
        )
        if warehouse_id is not None:
            stmt = stmt.where(InventoryBalance.warehouse_id == warehouse_id)
        if seller_id is not None:
            stmt = stmt.where(InventoryBalance.seller_id == seller_id)
        if variant_id is not None:
            stmt = stmt.where(InventoryBalance.variant_id == variant_id)
        if bin_id is not None:
            stmt = stmt.where(InventoryBalance.bin_id == bin_id)
        if qc_status:
            stmt = stmt.where(InventoryLot.qc_status == qc_status)
        if q:
            like = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    CatalogProduct.title.ilike(like),
                    ProductVariant.sku_code.ilike(like),
                    ProductVariant.variant_label.ilike(like),
                    Seller.business_name.ilike(like),
                    InventoryLot.lot_number.ilike(like),
                    WarehouseBin.bin_code.ilike(like),
                )
            )
        stmt = stmt.order_by(
            InventoryBalance.updated_at.desc(),
            CatalogProduct.title.asc(),
            WarehouseBin.bin_code.asc(),
        )
        return [tuple(row) for row in self.db.execute(stmt).all()]

    def list_movements_with_details(
        self,
        *,
        warehouse_id: uuid.UUID,
        seller_id: uuid.UUID | None = None,
        variant_id: uuid.UUID | None = None,
        limit: int = 100,
    ) -> list[
        tuple[
            InventoryMovement,
            Seller,
            ProductVariant,
            CatalogProduct,
            WarehouseBin,
            InventoryLot,
            UserProfile | None,
        ]
    ]:
        stmt = (
            select(
                InventoryMovement,
                Seller,
                ProductVariant,
                CatalogProduct,
                WarehouseBin,
                InventoryLot,
                UserProfile,
            )
            .join(Seller, Seller.id == InventoryMovement.seller_id)
            .join(ProductVariant, ProductVariant.id == InventoryMovement.variant_id)
            .join(CatalogProduct, CatalogProduct.id == ProductVariant.catalog_product_id)
            .join(WarehouseBin, WarehouseBin.id == InventoryMovement.bin_id)
            .join(InventoryLot, InventoryLot.id == InventoryMovement.lot_id)
            .outerjoin(UserProfile, UserProfile.id == InventoryMovement.performed_by)
            .where(InventoryMovement.warehouse_id == warehouse_id)
        )
        if seller_id is not None:
            stmt = stmt.where(InventoryMovement.seller_id == seller_id)
        if variant_id is not None:
            stmt = stmt.where(InventoryMovement.variant_id == variant_id)
        stmt = stmt.order_by(InventoryMovement.created_at.desc()).limit(limit)
        return [tuple(row) for row in self.db.execute(stmt).all()]
