"""Service operations for Medicine, FacilityMedicine, and MedicineConsumption."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.facility import Facility
from app.models.medicine import FacilityMedicine, Medicine, MedicineConsumption
from app.schemas.consumption import MedicineConsumptionCreate, MedicineConsumptionUpdate
from app.schemas.facility_medicine import FacilityMedicineCreate, FacilityMedicineUpdate
from app.schemas.medicine import MedicineCreate, MedicineUpdate
from app.services.common import (
    commit_or_409,
    delete_or_409,
    ensure_date_order,
    get_or_404,
    paginate_select,
)


def list_medicines(
    db: Session,
    *,
    limit: int,
    offset: int,
    is_active: bool | None = None,
    medicine_category: str | None = None,
) -> tuple[list[Medicine], int]:
    """List catalogue medicines with optional filtering and pagination."""
    stmt = select(Medicine).order_by(Medicine.id)
    if is_active is not None:
        stmt = stmt.where(Medicine.is_active.is_(is_active))
    if medicine_category:
        stmt = stmt.where(Medicine.medicine_category == medicine_category.strip())
    return paginate_select(db, stmt, limit, offset)


def create_medicine(db: Session, payload: MedicineCreate) -> Medicine:
    """Create a medicine catalogue entry."""
    medicine = Medicine(**payload.model_dump())
    db.add(medicine)
    commit_or_409(
        db,
        medicine,
        conflict_detail=(
            f"Medicine with product_code '{payload.product_code}' already exists."
        ),
    )
    return medicine


def get_medicine(db: Session, medicine_id: int) -> Medicine:
    """Fetch a medicine by ID or raise 404."""
    return get_or_404(db, Medicine, medicine_id, "Medicine")


def update_medicine(
    db: Session, medicine_id: int, payload: MedicineUpdate
) -> Medicine:
    """Partially update a medicine catalogue entry."""
    medicine = get_medicine(db, medicine_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(medicine, field, value)
    commit_or_409(
        db,
        medicine,
        conflict_detail="Updated product_code conflicts with an existing medicine.",
    )
    return medicine


def delete_medicine(db: Session, medicine_id: int) -> None:
    """Delete an unreferenced medicine or raise 409 if referenced."""
    medicine = get_medicine(db, medicine_id)
    delete_or_409(
        db,
        medicine,
        conflict_detail=(
            "Medicine is linked to facility stock records. Deactivate it via PATCH "
            "(is_active=false) instead."
        ),
    )


def list_facility_medicines(
    db: Session,
    *,
    limit: int,
    offset: int,
    facility_id: int | None = None,
    medicine_id: int | None = None,
    is_active: bool | None = None,
) -> tuple[list[FacilityMedicine], int]:
    """List facility-medicine stocking links."""
    stmt = select(FacilityMedicine).order_by(FacilityMedicine.id)
    if facility_id is not None:
        stmt = stmt.where(FacilityMedicine.facility_id == facility_id)
    if medicine_id is not None:
        stmt = stmt.where(FacilityMedicine.medicine_id == medicine_id)
    if is_active is not None:
        stmt = stmt.where(FacilityMedicine.is_active.is_(is_active))
    return paginate_select(db, stmt, limit, offset)


def create_facility_medicine(
    db: Session, payload: FacilityMedicineCreate
) -> FacilityMedicine:
    """Create a facility-medicine link after checking both parent records exist."""
    get_or_404(db, Facility, payload.facility_id, "Facility")
    get_or_404(db, Medicine, payload.medicine_id, "Medicine")
    link = FacilityMedicine(**payload.model_dump())
    db.add(link)
    commit_or_409(
        db,
        link,
        conflict_detail="This medicine is already assigned to the specified facility.",
    )
    return link


def get_facility_medicine(db: Session, link_id: int) -> FacilityMedicine:
    """Fetch a facility-medicine record by ID or raise 404."""
    return get_or_404(db, FacilityMedicine, link_id, "FacilityMedicine")


def update_facility_medicine(
    db: Session, link_id: int, payload: FacilityMedicineUpdate
) -> FacilityMedicine:
    """Partially update facility-medicine stocking thresholds."""
    link = get_facility_medicine(db, link_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(link, field, value)
    commit_or_409(db, link)
    return link


def delete_facility_medicine(db: Session, link_id: int) -> None:
    """Delete an unreferenced facility-medicine record or raise 409."""
    link = get_facility_medicine(db, link_id)
    delete_or_409(
        db,
        link,
        conflict_detail=(
            "FacilityMedicine is referenced by consumption, batch, or delivery "
            "records. Deactivate it via PATCH (is_active=false) instead."
        ),
    )


def list_medicine_consumptions(
    db: Session,
    *,
    limit: int,
    offset: int,
    facility_medicine_id: int | None = None,
    facility_id: int | None = None,
    period_start_from: date | None = None,
    period_end_to: date | None = None,
) -> tuple[list[MedicineConsumption], int]:
    """List medicine consumption records with optional facility and period filters."""
    stmt = select(MedicineConsumption).order_by(
        MedicineConsumption.period_start, MedicineConsumption.id
    )
    if facility_medicine_id is not None:
        stmt = stmt.where(
            MedicineConsumption.facility_medicine_id == facility_medicine_id
        )
    if facility_id is not None:
        stmt = stmt.join(FacilityMedicine).where(
            FacilityMedicine.facility_id == facility_id
        )
    if period_start_from is not None:
        stmt = stmt.where(MedicineConsumption.period_start >= period_start_from)
    if period_end_to is not None:
        stmt = stmt.where(MedicineConsumption.period_end <= period_end_to)
    return paginate_select(db, stmt, limit, offset)


def create_medicine_consumption(
    db: Session, payload: MedicineConsumptionCreate
) -> MedicineConsumption:
    """Create a historical medicine consumption record."""
    get_or_404(db, FacilityMedicine, payload.facility_medicine_id, "FacilityMedicine")
    record = MedicineConsumption(**payload.model_dump())
    db.add(record)
    commit_or_409(
        db,
        record,
        conflict_detail=(
            "A consumption record already exists for this facility_medicine_id and "
            "reporting period."
        ),
    )
    return record


def get_medicine_consumption(
    db: Session, consumption_id: int
) -> MedicineConsumption:
    """Fetch a medicine consumption record by ID or raise 404."""
    return get_or_404(db, MedicineConsumption, consumption_id, "MedicineConsumption")


def update_medicine_consumption(
    db: Session, consumption_id: int, payload: MedicineConsumptionUpdate
) -> MedicineConsumption:
    """Partially update a medicine consumption record."""
    record = get_medicine_consumption(db, consumption_id)
    updates = payload.model_dump(exclude_unset=True)
    new_start = updates.get("period_start", record.period_start)
    new_end = updates.get("period_end", record.period_end)
    ensure_date_order(new_start, new_end, "period_start", "period_end")
    for field, value in updates.items():
        setattr(record, field, value)
    commit_or_409(
        db,
        record,
        conflict_detail=(
            "Updated consumption record conflicts with an existing reporting period."
        ),
    )
    return record


def delete_medicine_consumption(db: Session, consumption_id: int) -> None:
    """Delete a medicine consumption record."""
    record = get_medicine_consumption(db, consumption_id)
    delete_or_409(db, record)
