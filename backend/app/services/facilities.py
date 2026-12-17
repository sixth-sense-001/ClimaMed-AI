"""Service operations for Facility records."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.facility import Facility
from app.schemas.facility import FacilityCreate, FacilityUpdate
from app.services.common import commit_or_409, delete_or_409, get_or_404, paginate_select


def list_facilities(
    db: Session,
    *,
    limit: int,
    offset: int,
    is_active: bool | None = None,
    district: str | None = None,
    country: str | None = None,
) -> tuple[list[Facility], int]:
    """List facilities with optional filtering and pagination."""
    stmt = select(Facility).order_by(Facility.id)
    if is_active is not None:
        stmt = stmt.where(Facility.is_active.is_(is_active))
    if district:
        stmt = stmt.where(Facility.district == district.strip())
    if country:
        stmt = stmt.where(Facility.country == country.strip())
    return paginate_select(db, stmt, limit, offset)


def create_facility(db: Session, payload: FacilityCreate) -> Facility:
    """Create a new pilot facility."""
    facility = Facility(**payload.model_dump())
    db.add(facility)
    commit_or_409(
        db,
        facility,
        conflict_detail=(
            f"Facility with facility_code '{payload.facility_code}' already exists."
        ),
    )
    return facility


def get_facility(db: Session, facility_id: int) -> Facility:
    """Fetch a facility by ID or raise 404."""
    return get_or_404(db, Facility, facility_id, "Facility")


def update_facility(
    db: Session, facility_id: int, payload: FacilityUpdate
) -> Facility:
    """Apply partial updates to an existing facility."""
    facility = get_facility(db, facility_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(facility, field, value)
    commit_or_409(
        db,
        facility,
        conflict_detail="Updated facility_code conflicts with an existing facility.",
    )
    return facility


def delete_facility(db: Session, facility_id: int) -> None:
    """Delete an unreferenced facility or raise 409 if historical records exist."""
    facility = get_facility(db, facility_id)
    delete_or_409(
        db,
        facility,
        conflict_detail=(
            "Facility is referenced by historical observations, medicines, or "
            "deliveries. Deactivate it via PATCH (is_active=false) instead."
        ),
    )
