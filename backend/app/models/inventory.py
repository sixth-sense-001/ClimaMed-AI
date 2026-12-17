"""InventoryBatch, StockMovement, Delivery, and DeliveryItem ORM models."""

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum as SqlEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import DeliveryStatus, MovementType
from app.models.mixins import CreatedAtMixin, TimestampMixin, utc_now

if TYPE_CHECKING:
    from app.models.facility import Facility
    from app.models.medicine import FacilityMedicine


class InventoryBatch(TimestampMixin, Base):
    """Tracks an individual medicine batch held by a facility."""

    __tablename__ = "inventory_batches"
    __table_args__ = (
        CheckConstraint(
            "length(trim(batch_number)) > 0", name="batch_number_non_blank"
        ),
        CheckConstraint(
            "quantity_received >= 0", name="quantity_received_non_negative"
        ),
        CheckConstraint(
            "quantity_remaining >= 0", name="quantity_remaining_non_negative"
        ),
        CheckConstraint(
            "quantity_remaining <= quantity_received",
            name="quantity_remaining_lte_received",
        ),
        CheckConstraint("expiry_date >= received_date", name="expiry_after_received"),
        CheckConstraint(
            "unit_cost IS NULL OR unit_cost >= 0.0",
            name="unit_cost_non_negative",
        ),
        UniqueConstraint(
            "facility_medicine_id",
            "batch_number",
            name="facility_medicine_batch_number",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    facility_medicine_id: Mapped[int] = mapped_column(
        ForeignKey("facility_medicines.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    batch_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    quantity_received: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_remaining: Mapped[int] = mapped_column(Integer, nullable=False)
    received_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    unit_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    facility_medicine: Mapped["FacilityMedicine"] = relationship(
        back_populates="inventory_batches"
    )
    stock_movements: Mapped[list["StockMovement"]] = relationship(
        back_populates="inventory_batch",
        passive_deletes=True,
    )


class StockMovement(CreatedAtMixin, Base):
    """Auditable inventory movement record for a specific batch.

    ``quantity`` is strictly a positive magnitude (> 0); ``movement_type``
    determines the operational meaning and direction of the movement.
    """

    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_strictly_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    inventory_batch_id: Mapped[int] = mapped_column(
        ForeignKey("inventory_batches.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    movement_type: Mapped[MovementType] = mapped_column(
        SqlEnum(
            MovementType,
            native_enum=False,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            length=32,
        ),
        nullable=False,
        index=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    inventory_batch: Mapped["InventoryBatch"] = relationship(
        back_populates="stock_movements"
    )


class Delivery(TimestampMixin, Base):
    """Tracks medicine deliveries to a pilot facility."""

    __tablename__ = "deliveries"
    __table_args__ = (
        CheckConstraint(
            "delivery_reference IS NULL OR length(trim(delivery_reference)) > 0",
            name="delivery_reference_non_blank",
        ),
        CheckConstraint(
            "ordered_date IS NULL OR received_date IS NULL OR received_date >= ordered_date",
            name="received_after_ordered",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    delivery_reference: Mapped[str | None] = mapped_column(
        String(80), nullable=True, unique=True, index=True
    )
    supplier_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    ordered_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    received_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    delivery_status: Mapped[DeliveryStatus] = mapped_column(
        SqlEnum(
            DeliveryStatus,
            native_enum=False,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            length=32,
        ),
        default=DeliveryStatus.PENDING,
        nullable=False,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    facility: Mapped["Facility"] = relationship(back_populates="deliveries")
    items: Mapped[list["DeliveryItem"]] = relationship(
        back_populates="delivery",
        passive_deletes=True,
    )


class DeliveryItem(TimestampMixin, Base):
    """Individual medicine line item belonging to a facility delivery."""

    __tablename__ = "delivery_items"
    __table_args__ = (
        CheckConstraint(
            "quantity_ordered >= 0", name="quantity_ordered_non_negative"
        ),
        CheckConstraint(
            "quantity_received >= 0", name="quantity_received_non_negative"
        ),
        CheckConstraint(
            "quantity_received <= quantity_ordered",
            name="quantity_received_lte_ordered",
        ),
        UniqueConstraint(
            "delivery_id",
            "facility_medicine_id",
            name="delivery_facility_medicine",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    delivery_id: Mapped[int] = mapped_column(
        ForeignKey("deliveries.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    facility_medicine_id: Mapped[int] = mapped_column(
        ForeignKey("facility_medicines.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    quantity_ordered: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_received: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    delivery: Mapped["Delivery"] = relationship(back_populates="items")
    facility_medicine: Mapped["FacilityMedicine"] = relationship(
        back_populates="delivery_items"
    )
