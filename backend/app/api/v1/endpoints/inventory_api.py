"""Inventory, stock movement, and delivery endpoints."""

from datetime import date, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.enums import DeliveryStatus, MovementType
from app.schemas.common import PaginatedResponse
from app.schemas.delivery import (
    DeliveryCreate,
    DeliveryItemCreate,
    DeliveryItemResponse,
    DeliveryItemUpdate,
    DeliveryResponse,
    DeliveryUpdate,
)
from app.schemas.inventory_batch import (
    InventoryBatchCreate,
    InventoryBatchResponse,
    InventoryBatchUpdate,
)
from app.schemas.stock_movement import (
    StockMovementCreate,
    StockMovementResponse,
    StockMovementUpdate,
)
from app.services import inventory as inventory_service

router = APIRouter(tags=["inventory"])


# --- Inventory batches ---

@router.get(
    "/inventory-batches",
    response_model=PaginatedResponse[InventoryBatchResponse],
)
def list_inventory_batches(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    facility_medicine_id: int | None = None,
    facility_id: int | None = None,
    batch_number: str | None = None,
    expiry_before: date | None = None,
    db: Session = Depends(get_db),
):
    items, total = inventory_service.list_inventory_batches(
        db, limit=limit, offset=offset,
        facility_medicine_id=facility_medicine_id, facility_id=facility_id,
        batch_number=batch_number, expiry_before=expiry_before,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "/inventory-batches",
    response_model=InventoryBatchResponse,
    status_code=201,
)
def create_inventory_batch(
    payload: InventoryBatchCreate, db: Session = Depends(get_db)
):
    return inventory_service.create_inventory_batch(db, payload)


@router.get(
    "/inventory-batches/{batch_id}", response_model=InventoryBatchResponse
)
def get_inventory_batch(batch_id: int, db: Session = Depends(get_db)):
    return inventory_service.get_inventory_batch(db, batch_id)


@router.patch(
    "/inventory-batches/{batch_id}", response_model=InventoryBatchResponse
)
def update_inventory_batch(
    batch_id: int, payload: InventoryBatchUpdate, db: Session = Depends(get_db)
):
    return inventory_service.update_inventory_batch(db, batch_id, payload)


@router.delete("/inventory-batches/{batch_id}", status_code=204)
def delete_inventory_batch(batch_id: int, db: Session = Depends(get_db)):
    inventory_service.delete_inventory_batch(db, batch_id)


# --- Stock movements ---

@router.get(
    "/stock-movements",
    response_model=PaginatedResponse[StockMovementResponse],
)
def list_stock_movements(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    inventory_batch_id: int | None = None,
    facility_id: int | None = None,
    movement_type: MovementType | None = None,
    occurred_from: datetime | None = None,
    occurred_to: datetime | None = None,
    db: Session = Depends(get_db),
):
    items, total = inventory_service.list_stock_movements(
        db, limit=limit, offset=offset,
        inventory_batch_id=inventory_batch_id, facility_id=facility_id,
        movement_type=movement_type,
        occurred_from=occurred_from, occurred_to=occurred_to,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "/stock-movements",
    response_model=StockMovementResponse,
    status_code=201,
)
def create_stock_movement(
    payload: StockMovementCreate, db: Session = Depends(get_db)
):
    return inventory_service.create_stock_movement(db, payload)


@router.get("/stock-movements/{movement_id}", response_model=StockMovementResponse)
def get_stock_movement(movement_id: int, db: Session = Depends(get_db)):
    return inventory_service.get_stock_movement(db, movement_id)


@router.patch(
    "/stock-movements/{movement_id}", response_model=StockMovementResponse
)
def update_stock_movement(
    movement_id: int, payload: StockMovementUpdate, db: Session = Depends(get_db)
):
    return inventory_service.update_stock_movement(db, movement_id, payload)


@router.delete("/stock-movements/{movement_id}", status_code=204)
def delete_stock_movement(movement_id: int, db: Session = Depends(get_db)):
    inventory_service.delete_stock_movement(db, movement_id)


# --- Deliveries ---

@router.get("/deliveries", response_model=PaginatedResponse[DeliveryResponse])
def list_deliveries(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    facility_id: int | None = None,
    delivery_status: DeliveryStatus | None = None,
    ordered_from: date | None = None,
    ordered_to: date | None = None,
    db: Session = Depends(get_db),
):
    items, total = inventory_service.list_deliveries(
        db, limit=limit, offset=offset, facility_id=facility_id,
        delivery_status=delivery_status,
        ordered_from=ordered_from, ordered_to=ordered_to,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post("/deliveries", response_model=DeliveryResponse, status_code=201)
def create_delivery(payload: DeliveryCreate, db: Session = Depends(get_db)):
    return inventory_service.create_delivery(db, payload)


@router.get("/deliveries/{delivery_id}", response_model=DeliveryResponse)
def get_delivery(delivery_id: int, db: Session = Depends(get_db)):
    return inventory_service.get_delivery(db, delivery_id)


@router.patch("/deliveries/{delivery_id}", response_model=DeliveryResponse)
def update_delivery(
    delivery_id: int, payload: DeliveryUpdate, db: Session = Depends(get_db)
):
    return inventory_service.update_delivery(db, delivery_id, payload)


@router.delete("/deliveries/{delivery_id}", status_code=204)
def delete_delivery(delivery_id: int, db: Session = Depends(get_db)):
    inventory_service.delete_delivery(db, delivery_id)


# --- Delivery items ---

@router.get(
    "/deliveries/{delivery_id}/items",
    response_model=PaginatedResponse[DeliveryItemResponse],
)
def list_delivery_items(
    delivery_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    items, total = inventory_service.list_delivery_items(
        db, delivery_id, limit=limit, offset=offset
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "/deliveries/{delivery_id}/items",
    response_model=DeliveryItemResponse,
    status_code=201,
)
def create_delivery_item(
    delivery_id: int, payload: DeliveryItemCreate, db: Session = Depends(get_db)
):
    return inventory_service.create_delivery_item(db, delivery_id, payload)


@router.get("/delivery-items/{item_id}", response_model=DeliveryItemResponse)
def get_delivery_item(item_id: int, db: Session = Depends(get_db)):
    return inventory_service.get_delivery_item(db, item_id)


@router.patch(
    "/delivery-items/{item_id}", response_model=DeliveryItemResponse
)
def update_delivery_item(
    item_id: int, payload: DeliveryItemUpdate, db: Session = Depends(get_db)
):
    return inventory_service.update_delivery_item(db, item_id, payload)


@router.delete("/delivery-items/{item_id}", status_code=204)
def delete_delivery_item(item_id: int, db: Session = Depends(get_db)):
    inventory_service.delete_delivery_item(db, item_id)
