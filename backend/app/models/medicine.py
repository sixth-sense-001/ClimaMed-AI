"""Medicine, FacilityMedicine, and MedicineConsumption ORM models."""

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.facility import Facility
    from app.models.inventory import DeliveryItem, InventoryBatch


class Medicine(TimestampMixin, Base):
    """Medicine product in the ClimaMed AI catalogue."""

    __tablename__ = "medicines"
    __table_args__ = (
        CheckConstraint(
            "length(trim(product_code)) > 0", name="product_code_non_blank"
        ),
        CheckConstraint(
            "length(trim(generic_name)) > 0", name="generic_name_non_blank"
        ),
        CheckConstraint(
            "length(trim(medicine_category)) > 0", name="medicine_category_non_blank"
        ),
        CheckConstraint(
            "length(trim(inventory_unit)) > 0", name="inventory_unit_non_blank"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    product_code: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    generic_name: Mapped[str] = mapped_column(String(200), nullable=False)
    formulation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    strength: Mapped[str | None] = mapped_column(String(80), nullable=True)
    medicine_category: Mapped[str] = mapped_column(String(120), nullable=False)
    inventory_unit: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    facility_medicines: Mapped[list["FacilityMedicine"]] = relationship(
        back_populates="medicine",
        passive_deletes=True,
    )


class FacilityMedicine(TimestampMixin, Base):
    """Links a medicine product to a facility that stocks it."""

    __tablename__ = "facility_medicines"
    __table_args__ = (
        CheckConstraint(
            "lead_time_days IS NULL OR lead_time_days >= 0",
            name="lead_time_non_negative",
        ),
        CheckConstraint(
            "safety_stock_quantity IS NULL OR safety_stock_quantity >= 0",
            name="safety_stock_non_negative",
        ),
        CheckConstraint(
            "reorder_threshold IS NULL OR reorder_threshold >= 0",
            name="reorder_threshold_non_negative",
        ),
        UniqueConstraint("facility_id", "medicine_id", name="facility_medicine_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    medicine_id: Mapped[int] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    lead_time_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    safety_stock_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reorder_threshold: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    facility: Mapped["Facility"] = relationship(back_populates="facility_medicines")
    medicine: Mapped["Medicine"] = relationship(back_populates="facility_medicines")
    consumptions: Mapped[list["MedicineConsumption"]] = relationship(
        back_populates="facility_medicine",
        passive_deletes=True,
    )
    inventory_batches: Mapped[list["InventoryBatch"]] = relationship(
        back_populates="facility_medicine",
        passive_deletes=True,
    )
    delivery_items: Mapped[list["DeliveryItem"]] = relationship(
        back_populates="facility_medicine",
        passive_deletes=True,
    )


class MedicineConsumption(TimestampMixin, Base):
    """Historical medicine dispensing/consumption record for a facility-medicine."""

    __tablename__ = "medicine_consumptions"
    __table_args__ = (
        CheckConstraint(
            "quantity_dispensed >= 0", name="quantity_dispensed_non_negative"
        ),
        CheckConstraint("period_end >= period_start", name="period_order"),
        UniqueConstraint(
            "facility_medicine_id",
            "period_start",
            "period_end",
            name="facility_medicine_period",
        ),
        Index(
            "ix_medicine_consumptions_fm_period",
            "facility_medicine_id",
            "period_start",
            "period_end",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    facility_medicine_id: Mapped[int] = mapped_column(
        ForeignKey("facility_medicines.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    period_start: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    period_end: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    quantity_dispensed: Mapped[int] = mapped_column(Integer, nullable=False)
    data_source: Mapped[str | None] = mapped_column(String(160), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    facility_medicine: Mapped["FacilityMedicine"] = relationship(
        back_populates="consumptions"
    )
