"""Warehouse staff foundation endpoints (/api/v1/warehouse)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, require_warehouse_access, require_warehouse_or_admin
from app.schemas.inventory import (
    InboundFilterStatus,
    InboundShipmentResponse,
    InventoryAdjustRequest,
    InventoryBalanceItemResponse,
    InventoryMovementResponse,
    InventoryTransferRequest,
    WarehouseBinCreateRequest,
    WarehouseBinResponse,
    WarehouseInventoryListResponse,
    WarehouseReceiveRequest,
)
from app.schemas.orders import (
    CompletePickRequest,
    DispatchShipmentRequest,
    PackShipmentRequest,
    PickTaskResponse,
    WarehouseOrderSummaryResponse,
    WarehouseShipmentResponse,
)
from app.schemas.portals import WarehouseSummaryResponse, WarehouseZoneResponse
from app.services.fulfilment_service import FulfilmentService
from app.services.inventory_service import InventoryService
from app.services.portal_foundation_service import PortalFoundationService

router = APIRouter(prefix="/warehouse", tags=["Warehouse Operations"])


@router.get(
    "/my-warehouses",
    response_model=list[WarehouseSummaryResponse],
    summary="List warehouses assigned to the logged-in warehouse staff member",
)
def list_my_warehouses(
    ctx: AuthContext = Depends(require_warehouse_or_admin),
    db: Session = Depends(get_db),
) -> list[WarehouseSummaryResponse]:
    return PortalFoundationService(db).list_my_warehouses(ctx)


@router.get(
    "/{warehouse_id}/zones",
    response_model=list[WarehouseZoneResponse],
    summary="List zones for an assigned warehouse",
)
def list_warehouse_zones(
    warehouse_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> list[WarehouseZoneResponse]:
    return PortalFoundationService(db).list_warehouse_zones(warehouse_id)


@router.get(
    "/{warehouse_id}/bins",
    response_model=list[WarehouseBinResponse],
    summary="List bins for an assigned warehouse",
)
def list_warehouse_bins(
    warehouse_id: uuid.UUID,
    zone_id: uuid.UUID | None = Query(default=None),
    is_pickable: bool | None = Query(default=None),
    _ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> list[WarehouseBinResponse]:
    return InventoryService(db).list_warehouse_bins(
        warehouse_id,
        zone_id=zone_id,
        is_pickable=is_pickable,
    )


@router.post(
    "/{warehouse_id}/bins",
    response_model=WarehouseBinResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a bin inside an existing zone of an assigned warehouse",
)
def create_warehouse_bin(
    warehouse_id: uuid.UUID,
    payload: WarehouseBinCreateRequest,
    _ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> WarehouseBinResponse:
    return InventoryService(db).create_warehouse_bin(warehouse_id, payload)


@router.get(
    "/{warehouse_id}/inbound-shipments",
    response_model=list[InboundShipmentResponse],
    summary="List incoming seller inbound deliveries (ASNs) assigned to this warehouse",
)
def list_warehouse_inbound_shipments(
    warehouse_id: uuid.UUID,
    inbound_status: InboundFilterStatus | None = Query(default=None, alias="status"),
    _ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> list[InboundShipmentResponse]:
    return InventoryService(db).list_warehouse_inbounds(warehouse_id, status=inbound_status)


@router.post(
    "/{warehouse_id}/inbound-shipments/{inbound_id}/arrive",
    response_model=InboundShipmentResponse,
    summary="Mark a submitted or in-transit inbound shipment as arrived at the dock",
)
def mark_warehouse_inbound_arrived(
    warehouse_id: uuid.UUID,
    inbound_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> InboundShipmentResponse:
    return InventoryService(db).mark_inbound_arrived(warehouse_id, inbound_id)


@router.post(
    "/{warehouse_id}/inbound-shipments/{inbound_id}/receive",
    response_model=InboundShipmentResponse,
    summary="Inspect accepted vs rejected quantities, record lot/expiry, and confirm inbound receipt",
)
def confirm_warehouse_inbound_receipt(
    warehouse_id: uuid.UUID,
    inbound_id: uuid.UUID,
    payload: WarehouseReceiveRequest,
    ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> InboundShipmentResponse:
    return InventoryService(db).confirm_inbound_receipt(ctx, warehouse_id, inbound_id, payload)


@router.get(
    "/{warehouse_id}/inventory",
    response_model=WarehouseInventoryListResponse,
    summary="List warehouse inventory balances with available and reserved quantities",
)
def list_warehouse_inventory(
    warehouse_id: uuid.UUID,
    seller_id: uuid.UUID | None = Query(default=None),
    variant_id: uuid.UUID | None = Query(default=None),
    bin_id: uuid.UUID | None = Query(default=None),
    qc_status: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    _ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> WarehouseInventoryListResponse:
    return InventoryService(db).list_warehouse_inventory(
        warehouse_id,
        seller_id=seller_id,
        variant_id=variant_id,
        bin_id=bin_id,
        qc_status=qc_status,
        q=q,
    )


@router.get(
    "/{warehouse_id}/inventory/movements",
    response_model=list[InventoryMovementResponse],
    summary="List append-only inventory movement audit history for this warehouse",
)
def list_warehouse_inventory_movements(
    warehouse_id: uuid.UUID,
    seller_id: uuid.UUID | None = Query(default=None),
    variant_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> list[InventoryMovementResponse]:
    return InventoryService(db).list_warehouse_movements(
        warehouse_id,
        seller_id=seller_id,
        variant_id=variant_id,
        limit=limit,
    )


@router.post(
    "/{warehouse_id}/inventory/transfer",
    response_model=InventoryBalanceItemResponse,
    summary="Putaway or transfer unreserved inventory between warehouse bins with balanced ledger entries",
)
def transfer_warehouse_inventory(
    warehouse_id: uuid.UUID,
    payload: InventoryTransferRequest,
    ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> InventoryBalanceItemResponse:
    return InventoryService(db).transfer_inventory(ctx, warehouse_id, payload)


@router.post(
    "/{warehouse_id}/inventory/adjust",
    response_model=InventoryBalanceItemResponse,
    summary="Adjust inventory balance (cycle count or damage write-off) with mandatory audit reason",
)
def adjust_warehouse_inventory(
    warehouse_id: uuid.UUID,
    payload: InventoryAdjustRequest,
    ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> InventoryBalanceItemResponse:
    return InventoryService(db).adjust_inventory(ctx, warehouse_id, payload)


@router.get(
    "/{warehouse_id}/orders",
    response_model=list[WarehouseOrderSummaryResponse],
    summary="List customer orders assigned to this warehouse for picking, packing, and dispatch",
)
def list_warehouse_orders(
    warehouse_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> list[WarehouseOrderSummaryResponse]:
    return FulfilmentService(db).list_warehouse_orders(warehouse_id)


@router.get(
    "/{warehouse_id}/pick-tasks",
    response_model=list[PickTaskResponse],
    summary="List order pick tasks for an assigned warehouse",
)
def list_warehouse_pick_tasks(
    warehouse_id: uuid.UUID,
    task_status: str | None = Query(default=None, alias="status"),
    _ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> list[PickTaskResponse]:
    return FulfilmentService(db).list_pick_tasks(warehouse_id, status=task_status)


@router.post(
    "/{warehouse_id}/pick-tasks/{pick_task_id}/claim",
    response_model=PickTaskResponse,
    summary="Accept/claim a queued pick task for picking",
)
def claim_warehouse_pick_task(
    warehouse_id: uuid.UUID,
    pick_task_id: uuid.UUID,
    ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> PickTaskResponse:
    return FulfilmentService(db).claim_pick_task(ctx, warehouse_id, pick_task_id)


@router.post(
    "/{warehouse_id}/pick-tasks/{pick_task_id}/complete-pick",
    response_model=WarehouseShipmentResponse,
    summary="Confirm picked quantities and stage a shipment in pending_pack state",
)
def complete_warehouse_pick_task(
    warehouse_id: uuid.UUID,
    pick_task_id: uuid.UUID,
    payload: CompletePickRequest | None = None,
    ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> WarehouseShipmentResponse:
    return FulfilmentService(db).complete_pick_task(ctx, warehouse_id, pick_task_id, payload)


@router.get(
    "/{warehouse_id}/shipments",
    response_model=list[WarehouseShipmentResponse],
    summary="List warehouse shipments awaiting packing, ready for dispatch, or dispatched",
)
def list_warehouse_shipments(
    warehouse_id: uuid.UUID,
    shipment_status: str | None = Query(default=None, alias="status"),
    _ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> list[WarehouseShipmentResponse]:
    return FulfilmentService(db).list_shipments(warehouse_id, status=shipment_status)


@router.post(
    "/{warehouse_id}/shipments/{shipment_id}/pack",
    response_model=WarehouseShipmentResponse,
    summary="Record package weight/dimensions and complete packing",
)
def pack_warehouse_shipment(
    warehouse_id: uuid.UUID,
    shipment_id: uuid.UUID,
    payload: PackShipmentRequest,
    ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> WarehouseShipmentResponse:
    return FulfilmentService(db).pack_shipment(ctx, warehouse_id, shipment_id, payload)


@router.post(
    "/{warehouse_id}/shipments/{shipment_id}/dispatch",
    response_model=WarehouseShipmentResponse,
    summary="Record carrier and AWB tracking number, dispatch parcel, and deduct stock atomically",
)
def dispatch_warehouse_shipment(
    warehouse_id: uuid.UUID,
    shipment_id: uuid.UUID,
    payload: DispatchShipmentRequest,
    ctx: AuthContext = Depends(require_warehouse_access),
    db: Session = Depends(get_db),
) -> WarehouseShipmentResponse:
    return FulfilmentService(db).dispatch_shipment(ctx, warehouse_id, shipment_id, payload)
