"""Service operations for InventoryBatch, StockMovement, Delivery, and DeliveryItem."""

from datetime import date, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.enums import DeliveryStatus, MovementType
from app.models.facility import Facility
from app.models.inventory import Delivery, DeliveryItem, InventoryBatch, StockMovement
from app.models.medicine import FacilityMedicine
from app.models.mixins import utc_now
from app.schemas.delivery import (
    DeliveryCreate,
    DeliveryItemCreate,
    DeliveryItemUpdate,
    DeliveryUpdate,
)
from app.schemas.inventory_batch import InventoryBatchCreate, InventoryBatchUpdate
from app.schemas.stock_movement import StockMovementCreate, StockMovementUpdate
from app.services.common import (
    commit_or_409,
    delete_or_409,
    ensure_date_order,
    ensure_lte,
    get_or_404,
    paginate_select,
)


def list_inventory_batches(
    db: Session,
    *,
    limit: int,
    offset: int,
    facility_medicine_id: int | None = None,
    facility_id: int | None = None,
    batch_number: str | None = None,
    expiry_before: date | None = None,
) -> tuple[list[InventoryBatch], int]:
    """List inventory batches with optional facility, batch, and expiry filters."""
    stmt = select(InventoryBatch).order_by(
        InventoryBatch.expiry_date, InventoryBatch.id
    )
    if facility_medicine_id is not None:
        stmt = stmt.where(InventoryBatch.facility_medicine_id == facility_medicine_id)
    if facility_id is not None:
        stmt = stmt.join(FacilityMedicine).where(
            FacilityMedicine.facility_id == facility_id
        )
    if batch_number:
        stmt = stmt.where(InventoryBatch.batch_number == batch_number.strip())
    if expiry_before is not None:
        stmt = stmt.where(InventoryBatch.expiry_date <= expiry_before)
    return paginate_select(db, stmt, limit, offset)


def create_inventory_batch(
    db: Session, payload: InventoryBatchCreate
) -> InventoryBatch:
    """Create a batch record after verifying facility_medicine exists."""
    get_or_404(db, FacilityMedicine, payload.facility_medicine_id, "FacilityMedicine")
    batch = InventoryBatch(**payload.model_dump())
    db.add(batch)
    commit_or_409(
        db,
        batch,
        conflict_detail=(
            f"Batch '{payload.batch_number}' already exists for this "
            "facility_medicine_id."
        ),
    )
    return batch


def get_inventory_batch(db: Session, batch_id: int) -> InventoryBatch:
    """Fetch an inventory batch by ID or raise 404."""
    return get_or_404(db, InventoryBatch, batch_id, "InventoryBatch")


def update_inventory_batch(
    db: Session, batch_id: int, payload: InventoryBatchUpdate
) -> InventoryBatch:
    """Partially update an inventory batch while enforcing batch invariants."""
    batch = get_inventory_batch(db, batch_id)
    updates = payload.model_dump(exclude_unset=True)
    new_received_qty = updates.get("quantity_received", batch.quantity_received)
    new_remaining_qty = updates.get("quantity_remaining", batch.quantity_remaining)
    new_received_date = updates.get("received_date", batch.received_date)
    new_expiry_date = updates.get("expiry_date", batch.expiry_date)

    ensure_lte(
        new_remaining_qty,
        new_received_qty,
        "quantity_remaining",
        "quantity_received",
    )
    ensure_date_order(
        new_received_date, new_expiry_date, "received_date", "expiry_date"
    )
    for field, value in updates.items():
        setattr(batch, field, value)
    commit_or_409(
        db,
        batch,
        conflict_detail="Updated batch_number conflicts with an existing batch.",
    )
    return batch


def delete_inventory_batch(db: Session, batch_id: int) -> None:
    """Delete an unreferenced inventory batch or raise 409 if movements exist."""
    batch = get_inventory_batch(db, batch_id)
    delete_or_409(
        db,
        batch,
        conflict_detail="Cannot delete batch with recorded stock movements.",
    )


def list_stock_movements(
    db: Session,
    *,
    limit: int,
    offset: int,
    inventory_batch_id: int | None = None,
    facility_id: int | None = None,
    movement_type: MovementType | None = None,
    occurred_from: datetime | None = None,
    occurred_to: datetime | None = None,
) -> tuple[list[StockMovement], int]:
    """List auditable stock movement records."""
    stmt = select(StockMovement).order_by(
        StockMovement.occurred_at, StockMovement.id
    )
    if inventory_batch_id is not None:
        stmt = stmt.where(StockMovement.inventory_batch_id == inventory_batch_id)
    if facility_id is not None:
        stmt = stmt.join(InventoryBatch).join(FacilityMedicine).where(
            FacilityMedicine.facility_id == facility_id
        )
    if movement_type is not None:
        stmt = stmt.where(StockMovement.movement_type == movement_type)
    if occurred_from is not None:
        stmt = stmt.where(StockMovement.occurred_at >= occurred_from)
    if occurred_to is not None:
        stmt = stmt.where(StockMovement.occurred_at <= occurred_to)
    return paginate_select(db, stmt, limit, offset)


def create_stock_movement(
    db: Session, payload: StockMovementCreate
) -> StockMovement:
    """Record a stock movement for an existing inventory batch."""
    get_or_404(db, InventoryBatch, payload.inventory_batch_id, "InventoryBatch")
    data = payload.model_dump()
    if data["occurred_at"] is None:
        data["occurred_at"] = utc_now()
    movement = StockMovement(**data)
    db.add(movement)
    commit_or_409(db, movement)
    return movement


def get_stock_movement(db: Session, movement_id: int) -> StockMovement:
    """Fetch a stock movement by ID or raise 404."""
    return get_or_404(db, StockMovement, movement_id, "StockMovement")


def update_stock_movement(
    db: Session, movement_id: int, payload: StockMovementUpdate
) -> StockMovement:
    """Update audit annotations (reference/notes) on a stock movement."""
    movement = get_stock_movement(db, movement_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(movement, field, value)
    commit_or_409(db, movement)
    return movement


def delete_stock_movement(db: Session, movement_id: int) -> None:
    """Delete a stock movement record."""
    movement = get_stock_movement(db, movement_id)
    delete_or_409(db, movement)


def list_deliveries(
    db: Session,
    *,
    limit: int,
    offset: int,
    facility_id: int | None = None,
    delivery_status: DeliveryStatus | None = None,
    ordered_from: date | None = None,
    ordered_to: date | None = None,
) -> tuple[list[Delivery], int]:
    """List deliveries with optional facility, status, and ordered date filters."""
    stmt = (
        select(Delivery)
        .options(selectinload(Delivery.items))
        .order_by(Delivery.id)
    )
    if facility_id is not None:
        stmt = stmt.where(Delivery.facility_id == facility_id)
    if delivery_status is not None:
        stmt = stmt.where(Delivery.delivery_status == delivery_status)
    if ordered_from is not None:
        stmt = stmt.where(Delivery.ordered_date >= ordered_from)
    if ordered_to is not None:
        stmt = stmt.where(Delivery.ordered_date <= ordered_to)
    return paginate_select(db, stmt, limit, offset)


def create_delivery(db: Session, payload: DeliveryCreate) -> Delivery:
    """Create a delivery header for an existing facility."""
    get_or_404(db, Facility, payload.facility_id, "Facility")
    delivery = Delivery(**payload.model_dump())
    db.add(delivery)
    commit_or_409(
        db,
        delivery,
        conflict_detail=(
            f"Delivery with delivery_reference '{payload.delivery_reference}' "
            "already exists."
        ),
    )
    return get_delivery(db, delivery.id)


def get_delivery(db: Session, delivery_id: int) -> Delivery:
    """Fetch a delivery including its line items or raise 404."""
    stmt = (
        select(Delivery)
        .options(selectinload(Delivery.items))
        .where(Delivery.id == delivery_id)
    )
    delivery = db.scalars(stmt).first()
    if delivery is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Delivery with id {delivery_id} was not found.",
        )
    return delivery


def update_delivery(
    db: Session, delivery_id: int, payload: DeliveryUpdate
) -> Delivery:
    """Partially update a delivery header while validating date order."""
    delivery = get_delivery(db, delivery_id)
    updates = payload.model_dump(exclude_unset=True)
    new_ordered = updates.get("ordered_date", delivery.ordered_date)
    new_received = updates.get("received_date", delivery.received_date)
    ensure_date_order(new_ordered, new_received, "ordered_date", "received_date")
    for field, value in updates.items():
        setattr(delivery, field, value)
    commit_or_409(
        db,
        delivery,
        conflict_detail="Updated delivery_reference conflicts with an existing delivery.",
    )
    return get_delivery(db, delivery.id)


def delete_delivery(db: Session, delivery_id: int) -> None:
    """Delete an unreferenced delivery or raise 409 if items exist."""
    delivery = get_or_404(db, Delivery, delivery_id, "Delivery")
    delete_or_409(
        db,
        delivery,
        conflict_detail="Cannot delete delivery that still contains delivery items.",
    )


def list_delivery_items(
    db: Session,
    delivery_id: int,
    *,
    limit: int,
    offset: int,
) -> tuple[list[DeliveryItem], int]:
    """List line items for a specific delivery."""
    get_or_404(db, Delivery, delivery_id, "Delivery")
    stmt = (
        select(DeliveryItem)
        .where(DeliveryItem.delivery_id == delivery_id)
        .order_by(DeliveryItem.id)
    )
    return paginate_select(db, stmt, limit, offset)


def create_delivery_item(
    db: Session, delivery_id: int, payload: DeliveryItemCreate
) -> DeliveryItem:
    """Add a medicine line item to an existing delivery."""
    delivery = get_or_404(db, Delivery, delivery_id, "Delivery")
    facility_medicine = get_or_404(
        db, FacilityMedicine, payload.facility_medicine_id, "FacilityMedicine"
    )
    if facility_medicine.facility_id != delivery.facility_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "facility_medicine_id does not belong to the delivery's facility."
            ),
        )
    item = DeliveryItem(delivery_id=delivery_id, **payload.model_dump())
    db.add(item)
    commit_or_409(
        db,
        item,
        conflict_detail=(
            "This facility_medicine_id is already present on the delivery."
        ),
    )
    return item


def get_delivery_item(db: Session, item_id: int) -> DeliveryItem:
    """Fetch a delivery item by ID or raise 404."""
    return get_or_404(db, DeliveryItem, item_id, "DeliveryItem")


def update_delivery_item(
    db: Session, item_id: int, payload: DeliveryItemUpdate
) -> DeliveryItem:
    """Partially update a delivery item while enforcing quantity_received <= quantity_ordered."""
    item = get_delivery_item(db, item_id)
    updates = payload.model_dump(exclude_unset=True)
    new_ordered = updates.get("quantity_ordered", item.quantity_ordered)
    new_received = updates.get("quantity_received", item.quantity_received)
    ensure_lte(new_received, new_ordered, "quantity_received", "quantity_ordered")
    for field, value in updates.items():
        setattr(item, field, value)
    commit_or_409(db, item)
    return item


def delete_delivery_item(db: Session, item_id: int) -> None:
    """Delete a delivery line item."""
    item = get_delivery_item(db, item_id)
    delete_or_409(db, item)
