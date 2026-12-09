"""Rural Manufacturing ERP SQLAlchemy models (suppliers, raw materials, BOM, production)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, TimestampMixin, default_uuid


class Supplier(Base, TimestampMixin):
    __tablename__ = "suppliers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    contact_person: Mapped[str | None] = mapped_column(String(150), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    gstin: Mapped[str | None] = mapped_column(String(15), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    district_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("districts.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class RawMaterial(Base, TimestampMixin):
    __tablename__ = "raw_materials"
    __table_args__ = (
        CheckConstraint(
            "unit_of_measure IN ('g', 'kg', 'ml', 'l', 'piece', 'meter', 'roll', 'bag')",
            name="chk_raw_materials_uom",
        ),
        CheckConstraint("qty_on_hand >= 0", name="chk_raw_materials_qty"),
        CheckConstraint("reorder_level >= 0", name="chk_raw_materials_reorder"),
        CheckConstraint("unit_cost >= 0", name="chk_raw_materials_cost"),
        UniqueConstraint("seller_id", "material_code", name="uq_raw_materials_seller_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    primary_supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    material_code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    unit_of_measure: Mapped[str] = mapped_column(String(20), nullable=False)
    qty_on_hand: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False, default=Decimal("0.000"))
    reorder_level: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False, default=Decimal("0.000"))
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))


class RawMaterialPurchase(Base, CreatedAtMixin):
    __tablename__ = "raw_material_purchases"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_rm_purchases_qty"),
        CheckConstraint("unit_cost >= 0", name="chk_rm_purchases_unit_cost"),
        CheckConstraint("total_cost >= 0", name="chk_rm_purchases_total_cost"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False
    )
    raw_material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False
    )
    invoice_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    purchased_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RawMaterialMovement(Base, CreatedAtMixin):
    __tablename__ = "raw_material_movements"
    __table_args__ = (
        CheckConstraint(
            "movement_type IN ('purchase_in', 'production_issue', 'wastage_out', 'adjustment')",
            name="chk_rm_movements_type",
        ),
        CheckConstraint("balance_after >= 0", name="chk_rm_movements_balance_after"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    raw_material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False
    )
    movement_type: Mapped[str] = mapped_column(String(30), nullable=False)
    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    reference_type: Mapped[str] = mapped_column(String(40), nullable=False)
    reference_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class BomItem(Base, TimestampMixin):
    __tablename__ = "bom_items"
    __table_args__ = (
        CheckConstraint("qty_per_unit > 0", name="chk_bom_items_qty"),
        CheckConstraint("wastage_percent >= 0 AND wastage_percent <= 100", name="chk_bom_items_wastage"),
        UniqueConstraint("seller_id", "variant_id", "raw_material_id", name="uq_bom_items_seller_variant_material"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False
    )
    raw_material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False
    )
    qty_per_unit: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    wastage_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))


class ProductionOrder(Base, TimestampMixin):
    __tablename__ = "production_orders"
    __table_args__ = (
        CheckConstraint("planned_qty > 0", name="chk_production_orders_planned"),
        CheckConstraint("produced_good_qty >= 0", name="chk_production_orders_good"),
        CheckConstraint("rejected_qty >= 0", name="chk_production_orders_rejected"),
        CheckConstraint("status IN ('planned', 'in_progress', 'completed', 'cancelled')", name="chk_production_orders_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    production_number: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="RESTRICT"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False
    )
    planned_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    produced_good_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="planned")
    target_warehouse_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    scheduled_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    scheduled_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    material_consumptions: Mapped[list[ProductionMaterialConsumption]] = relationship(
        back_populates="production_order", cascade="all, delete-orphan"
    )


class ProductionMaterialConsumption(Base, TimestampMixin):
    __tablename__ = "production_material_consumptions"
    __table_args__ = (
        CheckConstraint("planned_qty >= 0", name="chk_pmc_planned"),
        CheckConstraint("actual_consumed_qty >= 0", name="chk_pmc_actual"),
        UniqueConstraint("production_order_id", "raw_material_id", name="uq_pmc_po_material"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    production_order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("production_orders.id", ondelete="CASCADE"), nullable=False
    )
    raw_material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False
    )
    planned_qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    actual_consumed_qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False, default=Decimal("0.000"))

    production_order: Mapped[ProductionOrder] = relationship(back_populates="material_consumptions")
