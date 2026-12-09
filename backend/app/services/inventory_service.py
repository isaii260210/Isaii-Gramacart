"""Business service layer for Phase 4 inbound ASNs, receiving QC, inventory balances, and audit ledger."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.core.exceptions import AppException
from app.models.catalog import ProductVariant
from app.models.warehouse import (
    InboundShipment,
    InboundShipmentItem,
    InventoryBalance,
    InventoryLot,
    InventoryMovement,
    WarehouseBin,
)
from app.repositories.inventory_repository import InventoryRepository
from app.schemas.inventory import (
    InboundShipmentItemResponse,
    InboundShipmentResponse,
    InventoryAdjustRequest,
    InventoryBalanceItemResponse,
    InventoryMovementResponse,
    InventoryTotalsSummary,
    InventoryTransferRequest,
    SellerInboundCreateRequest,
    SellerInventoryListResponse,
    SellerWarehouseHubResponse,
    WarehouseBinCreateRequest,
    WarehouseBinResponse,
    WarehouseInventoryListResponse,
    WarehouseReceiveRequest,
)


def _variant_requires_expiry(variant: ProductVariant) -> bool:
    prod_attrs = variant.product.attributes or {}
    var_attrs = variant.variant_attributes or {}
    return bool(
        prod_attrs.get("requires_expiry")
        or prod_attrs.get("perishable")
        or var_attrs.get("requires_expiry")
        or var_attrs.get("perishable")
    )


def _is_balance_sellable(
    *,
    warehouse_active: bool,
    bin_active: bool,
    bin_pickable: bool,
    qc_status: str,
    expiry_date: date | None,
    available_qty: int,
) -> bool:
    if not (warehouse_active and bin_active and bin_pickable):
        return False
    if qc_status != "passed" or available_qty <= 0:
        return False
    if expiry_date is not None and expiry_date < date.today():
        return False
    return True


def _compute_summary(items: list[InventoryBalanceItemResponse]) -> InventoryTotalsSummary:
    return InventoryTotalsSummary(
        total_on_hand=sum(item.qty_on_hand for item in items),
        total_reserved=sum(item.qty_reserved for item in items),
        total_available=sum(item.available_qty for item in items),
        sellable_available=sum(item.available_qty for item in items if item.is_sellable),
    )


class InventoryService:
    """Enforces transactional stock invariants, strict seller/warehouse isolation, and audit history."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = InventoryRepository(db)

    def _serialize_shipments(self, shipments: list[InboundShipment]) -> list[InboundShipmentResponse]:
        if not shipments:
            return []
        variants_map = self.repo.get_variants_map(
            item.variant_id for s in shipments for item in s.items
        )
        sellers_map = self.repo.get_sellers_map(s.seller_id for s in shipments)
        warehouses_map = self.repo.get_warehouses_map(s.warehouse_id for s in shipments)

        result: list[InboundShipmentResponse] = []
        for s in shipments:
            seller = sellers_map.get(s.seller_id)
            wh = warehouses_map.get(s.warehouse_id)
            serialized_items: list[InboundShipmentItemResponse] = []
            for item in s.items:
                var = variants_map.get(item.variant_id)
                serialized_items.append(
                    InboundShipmentItemResponse(
                        id=item.id,
                        variant_id=item.variant_id,
                        sku_code=var.sku_code if var else "UNKNOWN",
                        product_title=var.product.title if var and var.product else "Unknown Product",
                        variant_label=var.variant_label if var else "Unknown",
                        requires_expiry=_variant_requires_expiry(var) if var else False,
                        seller_batch_code=item.seller_batch_code,
                        expiry_date=item.expiry_date,
                        expected_qty=item.expected_qty,
                        received_good_qty=item.received_good_qty,
                        received_damaged_qty=item.received_damaged_qty,
                        inspection_notes=item.inspection_notes,
                    )
                )
            result.append(
                InboundShipmentResponse(
                    id=s.id,
                    asn_number=s.asn_number,
                    seller_id=s.seller_id,
                    seller_business_name=seller.business_name if seller else "Unknown Seller",
                    warehouse_id=s.warehouse_id,
                    warehouse_code=wh.code if wh else "UNKNOWN",
                    warehouse_name=wh.name if wh else "Unknown Warehouse",
                    status=s.status,
                    carrier_name=s.carrier_name,
                    tracking_reference=s.tracking_reference,
                    expected_arrival_date=s.expected_arrival_date,
                    arrived_at=s.arrived_at,
                    received_by=s.received_by,
                    notes=s.notes,
                    created_at=s.created_at,
                    updated_at=s.updated_at,
                    items=serialized_items,
                )
            )
        return result

    def _serialize_balances(
        self,
        *,
        warehouse_id: uuid.UUID | None = None,
        seller_id: uuid.UUID | None = None,
        variant_id: uuid.UUID | None = None,
        bin_id: uuid.UUID | None = None,
        qc_status: str | None = None,
        q: str | None = None,
    ) -> list[InventoryBalanceItemResponse]:
        rows = self.repo.list_balances_with_details(
            warehouse_id=warehouse_id,
            seller_id=seller_id,
            variant_id=variant_id,
            bin_id=bin_id,
            qc_status=qc_status,
            q=q,
        )
        items: list[InventoryBalanceItemResponse] = []
        for bal, seller, variant, product, wh, wh_bin, zone, lot in rows:
            avail = max(0, bal.qty_on_hand - bal.qty_reserved)
            sellable = _is_balance_sellable(
                warehouse_active=wh.is_active,
                bin_active=wh_bin.is_active,
                bin_pickable=wh_bin.is_pickable,
                qc_status=lot.qc_status,
                expiry_date=lot.expiry_date,
                available_qty=avail,
            )
            items.append(
                InventoryBalanceItemResponse(
                    id=bal.id,
                    seller_id=bal.seller_id,
                    seller_business_name=seller.business_name,
                    variant_id=bal.variant_id,
                    sku_code=variant.sku_code,
                    product_title=product.title,
                    variant_label=variant.variant_label,
                    warehouse_id=bal.warehouse_id,
                    warehouse_code=wh.code,
                    warehouse_name=wh.name,
                    warehouse_city=wh.city,
                    bin_id=bal.bin_id,
                    bin_code=wh_bin.bin_code,
                    zone_code=zone.code,
                    zone_type=zone.zone_type,
                    is_pickable=wh_bin.is_pickable,
                    lot_id=bal.lot_id,
                    lot_number=lot.lot_number,
                    manufactured_date=lot.manufactured_date,
                    expiry_date=lot.expiry_date,
                    qc_status=lot.qc_status,
                    qty_on_hand=bal.qty_on_hand,
                    qty_reserved=bal.qty_reserved,
                    available_qty=avail,
                    is_sellable=sellable,
                    updated_at=bal.updated_at,
                )
            )
        return items

    def _apply_balance_delta(
        self,
        *,
        seller_id: uuid.UUID,
        variant_id: uuid.UUID,
        warehouse_id: uuid.UUID,
        bin_id: uuid.UUID,
        lot_id: uuid.UUID,
        qty_delta: int,
        movement_type: str,
        reference_type: str,
        reference_id: uuid.UUID,
        performed_by: uuid.UUID,
        reason: str | None,
        balance: InventoryBalance | None = None,
    ) -> InventoryBalance:
        target = balance or self.repo.get_balance_by_key(
            seller_id=seller_id,
            variant_id=variant_id,
            warehouse_id=warehouse_id,
            bin_id=bin_id,
            lot_id=lot_id,
            for_update=True,
        )
        if target is None:
            if qty_delta < 0:
                raise AppException(
                    422,
                    "NEGATIVE_INVENTORY_NOT_ALLOWED",
                    "Cannot deduct from a non-existent inventory balance.",
                )
            target = self.repo.create_balance(
                InventoryBalance(
                    seller_id=seller_id,
                    variant_id=variant_id,
                    warehouse_id=warehouse_id,
                    bin_id=bin_id,
                    lot_id=lot_id,
                    qty_on_hand=qty_delta,
                    qty_reserved=0,
                )
            )
        else:
            new_on_hand = target.qty_on_hand + qty_delta
            if new_on_hand < 0:
                raise AppException(
                    422,
                    "NEGATIVE_INVENTORY_NOT_ALLOWED",
                    "Inventory adjustment would result in negative stock.",
                )
            if new_on_hand < target.qty_reserved:
                raise AppException(
                    409,
                    "RESERVED_STOCK_VIOLATION",
                    "Cannot reduce on-hand stock below currently reserved quantity.",
                )
            target.qty_on_hand = new_on_hand
            self.db.flush()

        self.repo.add_movement(
            InventoryMovement(
                inventory_balance_id=target.id,
                seller_id=seller_id,
                variant_id=variant_id,
                warehouse_id=warehouse_id,
                bin_id=bin_id,
                lot_id=lot_id,
                movement_type=movement_type,
                qty_on_hand_delta=qty_delta,
                qty_reserved_delta=0,
                balance_on_hand_after=target.qty_on_hand,
                balance_reserved_after=target.qty_reserved,
                reference_type=reference_type,
                reference_id=reference_id,
                reason=reason,
                performed_by=performed_by,
            )
        )
        return target

    def _validate_active_warehouse_bin(
        self,
        warehouse_id: uuid.UUID,
        bin_id: uuid.UUID,
        *,
        label: str = "bin",
    ) -> WarehouseBin:
        wh_bin = self.repo.get_bin(bin_id)
        if wh_bin is None:
            raise AppException(404, "BIN_NOT_FOUND", f"Requested {label} was not found.")
        if wh_bin.warehouse_id != warehouse_id:
            raise AppException(
                403,
                "BIN_WAREHOUSE_MISMATCH",
                f"Requested {label} does not belong to this warehouse.",
            )
        if not wh_bin.is_active:
            raise AppException(422, "BIN_INACTIVE", f"Requested {label} is inactive.")
        return wh_bin

    def _create_unique_lot(
        self,
        *,
        requested_lot_number: str | None,
        fallback_prefix: str,
        seller_id: uuid.UUID,
        variant_id: uuid.UUID,
        warehouse_id: uuid.UUID,
        inbound_item_id: uuid.UUID,
        manufactured_date: date | None,
        expiry_date: date | None,
        qc_status: str,
    ) -> InventoryLot:
        if requested_lot_number:
            cleaned_lot = requested_lot_number.strip().upper()
            if self.repo.get_lot_by_number(cleaned_lot) is not None:
                raise AppException(
                    409,
                    "LOT_NUMBER_EXISTS",
                    f"Lot number {cleaned_lot} already exists.",
                )
            lot_number = cleaned_lot
        else:
            lot_number = f"{fallback_prefix}-{datetime.now(timezone.utc):%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"

        return self.repo.create_lot(
            InventoryLot(
                lot_number=lot_number,
                seller_id=seller_id,
                variant_id=variant_id,
                warehouse_id=warehouse_id,
                inbound_shipment_item_id=inbound_item_id,
                manufactured_date=manufactured_date,
                expiry_date=expiry_date,
                qc_status=qc_status,
            )
        )

    # ------------------------------------------------------------------
    # Approved Seller Operations (Read-only stock + Inbound ASN creation)
    # ------------------------------------------------------------------

    def list_seller_warehouses(self) -> list[SellerWarehouseHubResponse]:
        return [
            SellerWarehouseHubResponse.model_validate(wh)
            for wh in self.repo.list_active_warehouses()
        ]

    def list_seller_inventory(self, ctx: AuthContext) -> SellerInventoryListResponse:
        if ctx.seller_id is None:
            raise AppException(403, "SELLER_NOT_APPROVED", "Approved seller account required.")
        items = self._serialize_balances(seller_id=ctx.seller_id)
        return SellerInventoryListResponse(
            seller_id=ctx.seller_id,
            summary=_compute_summary(items),
            items=items,
        )

    def list_seller_inbounds(self, ctx: AuthContext) -> list[InboundShipmentResponse]:
        if ctx.seller_id is None:
            raise AppException(403, "SELLER_NOT_APPROVED", "Approved seller account required.")
        rows = self.repo.list_inbound_shipments_for_seller(ctx.seller_id)
        return self._serialize_shipments(rows)

    def create_seller_inbound(
        self,
        ctx: AuthContext,
        payload: SellerInboundCreateRequest,
    ) -> InboundShipmentResponse:
        if ctx.seller_id is None:
            raise AppException(403, "SELLER_NOT_APPROVED", "Approved seller account required.")

        wh = self.repo.get_warehouse(payload.warehouse_id)
        if wh is None or not wh.is_active:
            raise AppException(422, "WAREHOUSE_UNAVAILABLE", "Selected warehouse is not active.")

        seen_variants: set[uuid.UUID] = set()
        for item in payload.items:
            if item.variant_id in seen_variants:
                raise AppException(422, "DUPLICATE_VARIANT_IN_ASN", "Each product variant may appear only once per ASN.")
            seen_variants.add(item.variant_id)

        variants_map = self.repo.get_variants_map(seen_variants)
        today = date.today()
        for item in payload.items:
            var = variants_map.get(item.variant_id)
            if (
                var is None
                or not var.is_active
                or not var.product.is_active
                or var.product.moderation_status != "approved"
            ):
                raise AppException(
                    422,
                    "VARIANT_NOT_AVAILABLE",
                    "All ASN items must reference active, approved catalog product variants.",
                )
            if item.expiry_date is not None and item.expiry_date < today:
                raise AppException(
                    422,
                    "EXPIRED_STOCK_NOT_ALLOWED",
                    "Cannot create an inbound ASN for already expired stock.",
                )

        asn_number = f"ASN-{datetime.now(timezone.utc):%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
        shipment = InboundShipment(
            asn_number=asn_number,
            seller_id=ctx.seller_id,
            warehouse_id=wh.id,
            status="submitted" if payload.submit_immediately else "draft",
            carrier_name=payload.carrier_name.strip() if payload.carrier_name else None,
            tracking_reference=payload.tracking_reference.strip() if payload.tracking_reference else None,
            expected_arrival_date=payload.expected_arrival_date,
            notes=payload.notes.strip() if payload.notes else None,
        )
        for item in payload.items:
            shipment.items.append(
                InboundShipmentItem(
                    variant_id=item.variant_id,
                    seller_batch_code=item.seller_batch_code.strip() if item.seller_batch_code else None,
                    expiry_date=item.expiry_date,
                    expected_qty=item.expected_qty,
                    inspection_notes=item.inspection_notes.strip() if item.inspection_notes else None,
                )
            )
        self.repo.create_inbound_shipment(shipment)
        self.db.commit()
        created = self.repo.get_inbound_shipment(shipment.id)
        assert created is not None
        return self._serialize_shipments([created])[0]

    def submit_seller_inbound(
        self,
        ctx: AuthContext,
        inbound_id: uuid.UUID,
    ) -> InboundShipmentResponse:
        if ctx.seller_id is None:
            raise AppException(403, "SELLER_NOT_APPROVED", "Approved seller account required.")
        shipment = self.repo.get_inbound_shipment(inbound_id, for_update=True)
        if shipment is None:
            raise AppException(404, "INBOUND_NOT_FOUND", "Inbound shipment not found.")
        if shipment.seller_id != ctx.seller_id:
            raise AppException(403, "FORBIDDEN_ASN", "You do not own this inbound shipment.")
        if shipment.status != "draft":
            raise AppException(409, "INVALID_INBOUND_STATUS", "Only draft inbound shipments can be submitted.")
        shipment.status = "submitted"
        self.db.commit()
        updated = self.repo.get_inbound_shipment(shipment.id)
        assert updated is not None
        return self._serialize_shipments([updated])[0]

    # ------------------------------------------------------------------
    # Warehouse Staff Operations (Assigned warehouse scope enforced via deps + explicit checks)
    # ------------------------------------------------------------------

    def list_warehouse_bins(
        self,
        warehouse_id: uuid.UUID,
        *,
        zone_id: uuid.UUID | None = None,
        is_pickable: bool | None = None,
    ) -> list[WarehouseBinResponse]:
        if self.repo.get_warehouse(warehouse_id) is None:
            raise AppException(404, "WAREHOUSE_NOT_FOUND", "Warehouse not found.")
        bins = self.repo.list_bins(warehouse_id, zone_id=zone_id, is_pickable=is_pickable)
        return [
            WarehouseBinResponse(
                id=b.id,
                warehouse_id=b.warehouse_id,
                zone_id=b.zone_id,
                zone_code=b.zone.code,
                zone_name=b.zone.name,
                zone_type=b.zone.zone_type,
                bin_code=b.bin_code,
                is_pickable=b.is_pickable,
                max_weight_kg=b.max_weight_kg,
                is_active=b.is_active,
            )
            for b in bins
        ]

    def create_warehouse_bin(
        self,
        warehouse_id: uuid.UUID,
        payload: WarehouseBinCreateRequest,
    ) -> WarehouseBinResponse:
        if self.repo.get_warehouse(warehouse_id) is None:
            raise AppException(404, "WAREHOUSE_NOT_FOUND", "Warehouse not found.")
        zone = self.repo.get_zone_for_warehouse(payload.zone_id, warehouse_id)
        if zone is None:
            raise AppException(404, "ZONE_NOT_FOUND", "Zone not found in this warehouse.")
        code = payload.bin_code.strip().upper()
        if self.repo.get_bin_by_code(warehouse_id, code) is not None:
            raise AppException(409, "BIN_ALREADY_EXISTS", f"Bin code {code} already exists in this warehouse.")
        bin_obj = self.repo.create_bin(
            WarehouseBin(
                warehouse_id=warehouse_id,
                zone_id=zone.id,
                bin_code=code,
                is_pickable=payload.is_pickable,
                max_weight_kg=payload.max_weight_kg,
                is_active=True,
            )
        )
        self.db.commit()
        return WarehouseBinResponse(
            id=bin_obj.id,
            warehouse_id=bin_obj.warehouse_id,
            zone_id=zone.id,
            zone_code=zone.code,
            zone_name=zone.name,
            zone_type=zone.zone_type,
            bin_code=bin_obj.bin_code,
            is_pickable=bin_obj.is_pickable,
            max_weight_kg=bin_obj.max_weight_kg,
            is_active=bin_obj.is_active,
        )

    def list_warehouse_inbounds(
        self,
        warehouse_id: uuid.UUID,
        *,
        status: str | None = None,
    ) -> list[InboundShipmentResponse]:
        if self.repo.get_warehouse(warehouse_id) is None:
            raise AppException(404, "WAREHOUSE_NOT_FOUND", "Warehouse not found.")
        rows = self.repo.list_inbound_shipments_for_warehouse(warehouse_id, status=status)
        return self._serialize_shipments(rows)

    def mark_inbound_arrived(
        self,
        warehouse_id: uuid.UUID,
        inbound_id: uuid.UUID,
    ) -> InboundShipmentResponse:
        shipment = self.repo.get_inbound_shipment(inbound_id, for_update=True)
        if shipment is None:
            raise AppException(404, "INBOUND_NOT_FOUND", "Inbound shipment not found.")
        if shipment.warehouse_id != warehouse_id:
            raise AppException(403, "INBOUND_WAREHOUSE_MISMATCH", "Inbound shipment does not belong to this warehouse.")
        if shipment.status not in ("submitted", "in_transit"):
            raise AppException(
                409,
                "INVALID_INBOUND_STATUS",
                "Only submitted or in-transit inbound shipments can be marked arrived.",
            )
        shipment.status = "arrived"
        shipment.arrived_at = shipment.arrived_at or datetime.now(timezone.utc)
        self.db.commit()
        updated = self.repo.get_inbound_shipment(shipment.id)
        assert updated is not None
        return self._serialize_shipments([updated])[0]

    def confirm_inbound_receipt(
        self,
        ctx: AuthContext,
        warehouse_id: uuid.UUID,
        inbound_id: uuid.UUID,
        payload: WarehouseReceiveRequest,
    ) -> InboundShipmentResponse:
        wh = self.repo.get_warehouse(warehouse_id)
        if wh is None or not wh.is_active:
            raise AppException(404, "WAREHOUSE_NOT_FOUND", "Active warehouse not found.")

        try:
            shipment = self.repo.get_inbound_shipment(inbound_id, for_update=True)
            if shipment is None:
                raise AppException(404, "INBOUND_NOT_FOUND", "Inbound shipment not found.")
            if shipment.warehouse_id != warehouse_id:
                raise AppException(
                    403,
                    "INBOUND_WAREHOUSE_MISMATCH",
                    "Inbound shipment does not belong to this warehouse.",
                )
            if shipment.status in ("received_complete", "received_partial") or self.repo.has_inbound_receipt_movements(
                shipment.id
            ):
                raise AppException(
                    409,
                    "DUPLICATE_INBOUND_RECEIPT",
                    "This inbound shipment receipt has already been confirmed.",
                )
            if shipment.status not in ("submitted", "in_transit", "arrived", "inspecting"):
                raise AppException(
                    409,
                    "INVALID_INBOUND_STATUS",
                    "Inbound shipment must be submitted or arrived before receiving can be confirmed.",
                )

            db_items_by_id = {it.id: it for it in shipment.items}
            seen_item_ids: set[uuid.UUID] = set()
            for req_item in payload.items:
                if req_item.inbound_item_id in seen_item_ids:
                    raise AppException(422, "DUPLICATE_INBOUND_ITEM", "Duplicate inbound_item_id in receipt payload.")
                if req_item.inbound_item_id not in db_items_by_id:
                    raise AppException(
                        422,
                        "INVALID_INBOUND_ITEM",
                        "Receipt contains an item that does not belong to this inbound shipment.",
                    )
                seen_item_ids.add(req_item.inbound_item_id)

            if seen_item_ids != set(db_items_by_id.keys()):
                raise AppException(
                    422,
                    "INCOMPLETE_RECEIPT_ITEMS",
                    "All line items on the inbound shipment must be included when confirming receipt.",
                )

            total_received = sum(i.received_good_qty + i.received_damaged_qty for i in payload.items)
            if total_received <= 0:
                raise AppException(
                    422,
                    "EMPTY_RECEIPT",
                    "At least one unit (accepted or rejected/damaged) must be recorded to confirm receipt.",
                )

            variants_map = self.repo.get_variants_map(it.variant_id for it in shipment.items)
            today = date.today()
            default_quarantine_bin: WarehouseBin | None = None

            for req_item in payload.items:
                db_item = db_items_by_id[req_item.inbound_item_id]
                if req_item.received_good_qty + req_item.received_damaged_qty > db_item.expected_qty:
                    raise AppException(
                        422,
                        "EXCEEDS_EXPECTED_QTY",
                        f"Accepted + rejected quantity cannot exceed expected quantity ({db_item.expected_qty}).",
                    )

                variant = variants_map.get(db_item.variant_id)
                requires_expiry = _variant_requires_expiry(variant) if variant else False
                effective_expiry = req_item.expiry_date or db_item.expiry_date
                note_reason = req_item.inspection_notes.strip() if req_item.inspection_notes else f"Inbound {shipment.asn_number}"

                target_bin: WarehouseBin | None = None
                if req_item.received_good_qty > 0:
                    if req_item.target_bin_id is None:
                        raise AppException(
                            422,
                            "TARGET_BIN_REQUIRED",
                            "A destination warehouse bin is required when accepting good stock.",
                        )
                    target_bin = self._validate_active_warehouse_bin(
                        warehouse_id, req_item.target_bin_id, label="target bin"
                    )
                    if requires_expiry and effective_expiry is None:
                        raise AppException(
                            422,
                            "EXPIRY_DATE_REQUIRED",
                            f"Expiry date is required for perishable SKU {variant.sku_code if variant else db_item.variant_id}.",
                        )
                    if effective_expiry is not None and effective_expiry < today:
                        raise AppException(
                            422,
                            "EXPIRED_STOCK_NOT_ALLOWED",
                            "Expired items cannot be accepted into good inventory; record them as damaged/rejected.",
                        )

                    good_lot = self._create_unique_lot(
                        requested_lot_number=req_item.lot_number,
                        fallback_prefix=f"LOT-{wh.code}",
                        seller_id=shipment.seller_id,
                        variant_id=db_item.variant_id,
                        warehouse_id=warehouse_id,
                        inbound_item_id=db_item.id,
                        manufactured_date=req_item.manufactured_date,
                        expiry_date=effective_expiry,
                        qc_status="passed",
                    )
                    self._apply_balance_delta(
                        seller_id=shipment.seller_id,
                        variant_id=db_item.variant_id,
                        warehouse_id=warehouse_id,
                        bin_id=target_bin.id,
                        lot_id=good_lot.id,
                        qty_delta=req_item.received_good_qty,
                        movement_type="inbound_receive",
                        reference_type="inbound_shipment",
                        reference_id=shipment.id,
                        performed_by=ctx.profile.id,
                        reason=note_reason,
                    )

                if req_item.received_damaged_qty > 0:
                    if req_item.quarantine_bin_id is not None:
                        q_bin = self._validate_active_warehouse_bin(
                            warehouse_id, req_item.quarantine_bin_id, label="quarantine bin"
                        )
                    else:
                        if default_quarantine_bin is None:
                            default_quarantine_bin = self.repo.find_preferred_quarantine_bin(warehouse_id)
                        q_bin = default_quarantine_bin or target_bin
                        if q_bin is None:
                            raise AppException(
                                422,
                                "QUARANTINE_BIN_REQUIRED",
                                "Specify a warehouse quarantine bin for rejected/damaged items.",
                            )

                    dmg_lot_req = f"{req_item.lot_number.strip().upper()}-DMG" if req_item.lot_number else None
                    damaged_lot = self._create_unique_lot(
                        requested_lot_number=dmg_lot_req,
                        fallback_prefix=f"DMG-{wh.code}",
                        seller_id=shipment.seller_id,
                        variant_id=db_item.variant_id,
                        warehouse_id=warehouse_id,
                        inbound_item_id=db_item.id,
                        manufactured_date=req_item.manufactured_date,
                        expiry_date=effective_expiry,
                        qc_status="damaged",
                    )
                    self._apply_balance_delta(
                        seller_id=shipment.seller_id,
                        variant_id=db_item.variant_id,
                        warehouse_id=warehouse_id,
                        bin_id=q_bin.id,
                        lot_id=damaged_lot.id,
                        qty_delta=req_item.received_damaged_qty,
                        movement_type="inbound_receive",
                        reference_type="inbound_shipment",
                        reference_id=shipment.id,
                        performed_by=ctx.profile.id,
                        reason=f"Rejected/Damaged: {note_reason}",
                    )

                db_item.received_good_qty = req_item.received_good_qty
                db_item.received_damaged_qty = req_item.received_damaged_qty
                db_item.expiry_date = effective_expiry
                db_item.inspection_notes = req_item.inspection_notes.strip() if req_item.inspection_notes else None

            all_complete = all(
                (it.received_good_qty + it.received_damaged_qty) == it.expected_qty for it in shipment.items
            )
            shipment.status = "received_complete" if all_complete else "received_partial"
            shipment.received_by = ctx.profile.id
            shipment.arrived_at = shipment.arrived_at or datetime.now(timezone.utc)
            if payload.notes:
                shipment.notes = payload.notes.strip()

            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        confirmed = self.repo.get_inbound_shipment(inbound_id)
        assert confirmed is not None
        return self._serialize_shipments([confirmed])[0]

    def list_warehouse_inventory(
        self,
        warehouse_id: uuid.UUID,
        *,
        seller_id: uuid.UUID | None = None,
        variant_id: uuid.UUID | None = None,
        bin_id: uuid.UUID | None = None,
        qc_status: str | None = None,
        q: str | None = None,
    ) -> WarehouseInventoryListResponse:
        wh = self.repo.get_warehouse(warehouse_id)
        if wh is None:
            raise AppException(404, "WAREHOUSE_NOT_FOUND", "Warehouse not found.")
        items = self._serialize_balances(
            warehouse_id=warehouse_id,
            seller_id=seller_id,
            variant_id=variant_id,
            bin_id=bin_id,
            qc_status=qc_status,
            q=q,
        )
        return WarehouseInventoryListResponse(
            warehouse_id=wh.id,
            warehouse_code=wh.code,
            warehouse_name=wh.name,
            summary=_compute_summary(items),
            items=items,
        )

    def list_warehouse_movements(
        self,
        warehouse_id: uuid.UUID,
        *,
        seller_id: uuid.UUID | None = None,
        variant_id: uuid.UUID | None = None,
        limit: int = 100,
    ) -> list[InventoryMovementResponse]:
        if self.repo.get_warehouse(warehouse_id) is None:
            raise AppException(404, "WAREHOUSE_NOT_FOUND", "Warehouse not found.")
        rows = self.repo.list_movements_with_details(
            warehouse_id=warehouse_id,
            seller_id=seller_id,
            variant_id=variant_id,
            limit=limit,
        )
        return [
            InventoryMovementResponse(
                id=mov.id,
                inventory_balance_id=mov.inventory_balance_id,
                seller_id=mov.seller_id,
                seller_business_name=seller.business_name,
                variant_id=mov.variant_id,
                sku_code=variant.sku_code,
                product_title=product.title,
                variant_label=variant.variant_label,
                warehouse_id=mov.warehouse_id,
                bin_id=mov.bin_id,
                bin_code=wh_bin.bin_code,
                lot_id=mov.lot_id,
                lot_number=lot.lot_number,
                movement_type=mov.movement_type,
                qty_on_hand_delta=mov.qty_on_hand_delta,
                qty_reserved_delta=mov.qty_reserved_delta,
                balance_on_hand_after=mov.balance_on_hand_after,
                balance_reserved_after=mov.balance_reserved_after,
                reference_type=mov.reference_type,
                reference_id=mov.reference_id,
                reason=mov.reason,
                performed_by=mov.performed_by,
                performed_by_name=actor.full_name if actor else None,
                created_at=mov.created_at,
            )
            for mov, seller, variant, product, wh_bin, lot, actor in rows
        ]

    def adjust_inventory(
        self,
        ctx: AuthContext,
        warehouse_id: uuid.UUID,
        payload: InventoryAdjustRequest,
    ) -> InventoryBalanceItemResponse:
        if self.repo.get_warehouse(warehouse_id) is None:
            raise AppException(404, "WAREHOUSE_NOT_FOUND", "Warehouse not found.")
        try:
            balance = self.repo.get_balance_by_id(payload.inventory_balance_id, for_update=True)
            if balance is None:
                raise AppException(404, "INVENTORY_BALANCE_NOT_FOUND", "Inventory balance not found.")
            if balance.warehouse_id != warehouse_id:
                raise AppException(
                    403,
                    "INVENTORY_WAREHOUSE_MISMATCH",
                    "Inventory balance does not belong to this warehouse.",
                )

            self._apply_balance_delta(
                seller_id=balance.seller_id,
                variant_id=balance.variant_id,
                warehouse_id=balance.warehouse_id,
                bin_id=balance.bin_id,
                lot_id=balance.lot_id,
                qty_delta=payload.qty_delta,
                movement_type=payload.adjustment_type,
                reference_type="adjustment",
                reference_id=uuid.uuid4(),
                performed_by=ctx.profile.id,
                reason=payload.reason.strip(),
                balance=balance,
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        updated = self._serialize_balances(
            warehouse_id=warehouse_id,
            seller_id=balance.seller_id,
            variant_id=balance.variant_id,
            bin_id=balance.bin_id,
        )
        matched = [row for row in updated if row.id == balance.id]
        assert matched
        return matched[0]

    def transfer_inventory(
        self,
        ctx: AuthContext,
        warehouse_id: uuid.UUID,
        payload: InventoryTransferRequest,
    ) -> InventoryBalanceItemResponse:
        if self.repo.get_warehouse(warehouse_id) is None:
            raise AppException(404, "WAREHOUSE_NOT_FOUND", "Warehouse not found.")
        try:
            source = self.repo.get_balance_by_id(payload.source_balance_id, for_update=True)
            if source is None:
                raise AppException(404, "INVENTORY_BALANCE_NOT_FOUND", "Source inventory balance not found.")
            if source.warehouse_id != warehouse_id:
                raise AppException(
                    403,
                    "INVENTORY_WAREHOUSE_MISMATCH",
                    "Source inventory balance does not belong to this warehouse.",
                )

            dest_bin = self._validate_active_warehouse_bin(
                warehouse_id, payload.destination_bin_id, label="destination bin"
            )
            if dest_bin.id == source.bin_id:
                raise AppException(422, "SAME_BIN_TRANSFER", "Destination bin must differ from source bin.")

            available = source.qty_on_hand - source.qty_reserved
            if payload.quantity > available:
                raise AppException(
                    409,
                    "INSUFFICIENT_AVAILABLE_STOCK",
                    f"Only {available} unreserved units are available to transfer.",
                )

            out_type = "putaway_out" if payload.movement_kind == "putaway" else "bin_transfer_out"
            in_type = "putaway_in" if payload.movement_kind == "putaway" else "bin_transfer_in"
            ref_id = uuid.uuid4()
            note = (
                payload.reason.strip()
                if payload.reason
                else ("Putaway to storage bin" if payload.movement_kind == "putaway" else "Bin-to-bin transfer")
            )

            self._apply_balance_delta(
                seller_id=source.seller_id,
                variant_id=source.variant_id,
                warehouse_id=source.warehouse_id,
                bin_id=source.bin_id,
                lot_id=source.lot_id,
                qty_delta=-payload.quantity,
                movement_type=out_type,
                reference_type="bin_transfer",
                reference_id=ref_id,
                performed_by=ctx.profile.id,
                reason=note,
                balance=source,
            )
            dest_balance = self._apply_balance_delta(
                seller_id=source.seller_id,
                variant_id=source.variant_id,
                warehouse_id=source.warehouse_id,
                bin_id=dest_bin.id,
                lot_id=source.lot_id,
                qty_delta=payload.quantity,
                movement_type=in_type,
                reference_type="bin_transfer",
                reference_id=ref_id,
                performed_by=ctx.profile.id,
                reason=note,
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        updated = self._serialize_balances(
            warehouse_id=warehouse_id,
            seller_id=dest_balance.seller_id,
            variant_id=dest_balance.variant_id,
            bin_id=dest_balance.bin_id,
        )
        matched = [row for row in updated if row.id == dest_balance.id]
        assert matched
        return matched[0]
