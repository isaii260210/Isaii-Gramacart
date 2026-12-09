"""Sales history and applied AI prediction SQLAlchemy models."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, JSONBType, TimestampMixin, default_uuid


class SalesHistoryDaily(Base, TimestampMixin):
    __tablename__ = "sales_history_daily"
    __table_args__ = (
        CheckConstraint("units_sold >= 0", name="chk_sales_history_units"),
        CheckConstraint("gross_revenue >= 0", name="chk_sales_history_revenue"),
        CheckConstraint("avg_selling_price >= 0", name="chk_sales_history_avg_price"),
        CheckConstraint("stockout_hours BETWEEN 0 AND 24", name="chk_sales_history_stockout"),
        UniqueConstraint(
            "sales_date",
            "seller_id",
            "variant_id",
            "warehouse_id",
            "district_id",
            name="uq_sales_history_daily",
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    sales_date: Mapped[date] = mapped_column(Date, nullable=False)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    district_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("districts.id", ondelete="SET NULL"), nullable=True
    )
    units_sold: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gross_revenue: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    avg_selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    stockout_hours: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)


class AiModelArtifact(Base, CreatedAtMixin):
    __tablename__ = "ai_model_artifacts"
    __table_args__ = (UniqueConstraint("model_name", "model_version", name="uq_ai_model_name_version"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DemandForecast(Base, CreatedAtMixin):
    __tablename__ = "demand_forecasts"
    __table_args__ = (
        CheckConstraint("horizon_days IN (7, 14, 30, 60, 90)", name="chk_demand_forecasts_horizon"),
        CheckConstraint("predicted_units >= 0", name="chk_demand_forecasts_units"),
        CheckConstraint("confidence_low >= 0", name="chk_demand_forecasts_conf_low"),
        CheckConstraint("confidence_high >= confidence_low", name="chk_demand_forecasts_conf_high"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    model_artifact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_model_artifacts.id", ondelete="SET NULL"), nullable=True
    )
    forecast_date: Mapped[date] = mapped_column(Date, nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_units: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    confidence_low: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    confidence_high: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    feature_summary: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)


class InventoryPrediction(Base, CreatedAtMixin):
    __tablename__ = "inventory_predictions"
    __table_args__ = (
        CheckConstraint("current_available_qty >= 0", name="chk_inv_pred_avail"),
        CheckConstraint("predicted_daily_demand >= 0", name="chk_inv_pred_demand"),
        CheckConstraint("stockout_risk_level IN ('low', 'medium', 'high', 'critical')", name="chk_inv_pred_risk"),
        CheckConstraint("recommended_restock_qty >= 0", name="chk_inv_pred_restock"),
        CheckConstraint("recommended_production_qty >= 0", name="chk_inv_pred_prod"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    model_artifact_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_model_artifacts.id", ondelete="SET NULL"), nullable=True
    )
    prediction_date: Mapped[date] = mapped_column(Date, nullable=False)
    current_available_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_daily_demand: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    estimated_days_to_stockout: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    stockout_risk_level: Mapped[str] = mapped_column(String(20), nullable=False)
    recommended_restock_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    recommended_production_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class AiCatalogGeneration(Base, TimestampMixin):
    __tablename__ = "ai_catalog_generations"
    __table_args__ = (
        CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="chk_ai_cat_confidence",
        ),
        CheckConstraint("status IN ('draft', 'accepted', 'discarded')", name="chk_ai_cat_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=default_uuid)
    seller_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False
    )
    input_keywords: Mapped[str] = mapped_column(Text, nullable=False)
    input_attributes: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    suggested_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    suggested_title: Mapped[str] = mapped_column(String(250), nullable=False)
    suggested_description: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_hsn_code: Mapped[str | None] = mapped_column(String(8), nullable=True)
    suggested_attributes: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    suggested_price_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    suggested_price_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    linked_catalog_product_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("catalog_products.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
