"""Service operations for DiseaseObservation and ClimateObservation records."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.climate import ClimateObservation
from app.models.disease import DiseaseObservation
from app.models.facility import Facility
from app.schemas.climate import ClimateObservationCreate, ClimateObservationUpdate
from app.schemas.disease import (
    DiseaseObservationCreate,
    DiseaseObservationUpdate,
    DiseaseSummaryResponse,
)
from app.services.common import (
    commit_or_409,
    delete_or_409,
    ensure_date_order,
    get_or_404,
    paginate_select,
)


def list_diseases(db: Session) -> list[DiseaseSummaryResponse]:
    """Return distinct tracked diseases derived from recorded observations."""
    rows = db.execute(
        select(
            DiseaseObservation.disease_code,
            func.min(DiseaseObservation.disease_name).label("disease_name"),
            func.count(DiseaseObservation.id).label("observation_count"),
        )
        .group_by(DiseaseObservation.disease_code)
        .order_by(DiseaseObservation.disease_code)
    ).all()
    return [
        DiseaseSummaryResponse(
            disease_code=row.disease_code,
            disease_name=row.disease_name,
            observation_count=int(row.observation_count),
        )
        for row in rows
    ]


def list_disease_observations(
    db: Session,
    *,
    limit: int,
    offset: int,
    facility_id: int | None = None,
    disease_code: str | None = None,
    period_start_from: date | None = None,
    period_end_to: date | None = None,
) -> tuple[list[DiseaseObservation], int]:
    """List disease observations with optional facility, disease, and date filters."""
    stmt = select(DiseaseObservation).order_by(
        DiseaseObservation.period_start, DiseaseObservation.id
    )
    if facility_id is not None:
        stmt = stmt.where(DiseaseObservation.facility_id == facility_id)
    if disease_code:
        stmt = stmt.where(DiseaseObservation.disease_code == disease_code.strip())
    if period_start_from is not None:
        stmt = stmt.where(DiseaseObservation.period_start >= period_start_from)
    if period_end_to is not None:
        stmt = stmt.where(DiseaseObservation.period_end <= period_end_to)
    return paginate_select(db, stmt, limit, offset)


def create_disease_observation(
    db: Session, payload: DiseaseObservationCreate
) -> DiseaseObservation:
    """Create a disease observation after verifying the target facility exists."""
    get_or_404(db, Facility, payload.facility_id, "Facility")
    record = DiseaseObservation(**payload.model_dump())
    db.add(record)
    commit_or_409(
        db,
        record,
        conflict_detail=(
            "A disease observation already exists for this facility, disease_code, "
            "and reporting period."
        ),
    )
    return record


def get_disease_observation(db: Session, observation_id: int) -> DiseaseObservation:
    """Fetch a disease observation by ID or raise 404."""
    return get_or_404(db, DiseaseObservation, observation_id, "DiseaseObservation")


def update_disease_observation(
    db: Session, observation_id: int, payload: DiseaseObservationUpdate
) -> DiseaseObservation:
    """Partially update a disease observation while preserving period order."""
    record = get_disease_observation(db, observation_id)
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
            "Updated observation conflicts with an existing facility, disease_code, "
            "and reporting period."
        ),
    )
    return record


def delete_disease_observation(db: Session, observation_id: int) -> None:
    """Delete a disease observation record."""
    record = get_disease_observation(db, observation_id)
    delete_or_409(db, record)


def list_climate_observations(
    db: Session,
    *,
    limit: int,
    offset: int,
    facility_id: int | None = None,
    observed_from: date | None = None,
    observed_to: date | None = None,
) -> tuple[list[ClimateObservation], int]:
    """List climate observations with optional facility and date range filters."""
    stmt = select(ClimateObservation).order_by(
        ClimateObservation.observed_on, ClimateObservation.id
    )
    if facility_id is not None:
        stmt = stmt.where(ClimateObservation.facility_id == facility_id)
    if observed_from is not None:
        stmt = stmt.where(ClimateObservation.observed_on >= observed_from)
    if observed_to is not None:
        stmt = stmt.where(ClimateObservation.observed_on <= observed_to)
    return paginate_select(db, stmt, limit, offset)


def create_climate_observation(
    db: Session, payload: ClimateObservationCreate
) -> ClimateObservation:
    """Create a climate observation after verifying the target facility exists."""
    get_or_404(db, Facility, payload.facility_id, "Facility")
    record = ClimateObservation(**payload.model_dump())
    db.add(record)
    commit_or_409(
        db,
        record,
        conflict_detail=(
            "A climate observation already exists for this facility and date."
        ),
    )
    return record


def get_climate_observation(db: Session, observation_id: int) -> ClimateObservation:
    """Fetch a climate observation by ID or raise 404."""
    return get_or_404(db, ClimateObservation, observation_id, "ClimateObservation")


def update_climate_observation(
    db: Session, observation_id: int, payload: ClimateObservationUpdate
) -> ClimateObservation:
    """Partially update a climate observation."""
    record = get_climate_observation(db, observation_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, field, value)
    commit_or_409(
        db,
        record,
        conflict_detail=(
            "Updated climate observation conflicts with an existing facility and date."
        ),
    )
    return record


def delete_climate_observation(db: Session, observation_id: int) -> None:
    """Delete a climate observation record."""
    record = get_climate_observation(db, observation_id)
    delete_or_409(db, record)
