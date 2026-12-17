"""Disease, climate, consumption, and disease-summary endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.climate import (
    ClimateObservationCreate,
    ClimateObservationResponse,
    ClimateObservationUpdate,
)
from app.schemas.common import PaginatedResponse
from app.schemas.consumption import (
    MedicineConsumptionCreate,
    MedicineConsumptionResponse,
    MedicineConsumptionUpdate,
)
from app.schemas.disease import (
    DiseaseObservationCreate,
    DiseaseObservationResponse,
    DiseaseObservationUpdate,
    DiseaseSummaryResponse,
)
from app.services import medicines as medicine_service
from app.services import observations as observation_service

router = APIRouter(tags=["observations"])


# --- Disease catalogue summary ---

@router.get("/diseases", response_model=list[DiseaseSummaryResponse])
def list_diseases(db: Session = Depends(get_db)):
    return observation_service.list_diseases(db)


# --- Disease observations ---

@router.get(
    "/disease-observations",
    response_model=PaginatedResponse[DiseaseObservationResponse],
)
def list_disease_observations(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    facility_id: int | None = None,
    disease_code: str | None = None,
    period_start_from: date | None = None,
    period_end_to: date | None = None,
    db: Session = Depends(get_db),
):
    items, total = observation_service.list_disease_observations(
        db, limit=limit, offset=offset, facility_id=facility_id,
        disease_code=disease_code,
        period_start_from=period_start_from, period_end_to=period_end_to,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "/disease-observations",
    response_model=DiseaseObservationResponse,
    status_code=201,
)
def create_disease_observation(
    payload: DiseaseObservationCreate, db: Session = Depends(get_db)
):
    return observation_service.create_disease_observation(db, payload)


@router.get(
    "/disease-observations/{observation_id}",
    response_model=DiseaseObservationResponse,
)
def get_disease_observation(observation_id: int, db: Session = Depends(get_db)):
    return observation_service.get_disease_observation(db, observation_id)


@router.patch(
    "/disease-observations/{observation_id}",
    response_model=DiseaseObservationResponse,
)
def update_disease_observation(
    observation_id: int,
    payload: DiseaseObservationUpdate,
    db: Session = Depends(get_db),
):
    return observation_service.update_disease_observation(
        db, observation_id, payload
    )


@router.delete("/disease-observations/{observation_id}", status_code=204)
def delete_disease_observation(observation_id: int, db: Session = Depends(get_db)):
    observation_service.delete_disease_observation(db, observation_id)


# --- Climate observations ---

@router.get(
    "/climate-observations",
    response_model=PaginatedResponse[ClimateObservationResponse],
)
def list_climate_observations(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    facility_id: int | None = None,
    observed_from: date | None = None,
    observed_to: date | None = None,
    db: Session = Depends(get_db),
):
    items, total = observation_service.list_climate_observations(
        db, limit=limit, offset=offset, facility_id=facility_id,
        observed_from=observed_from, observed_to=observed_to,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "/climate-observations",
    response_model=ClimateObservationResponse,
    status_code=201,
)
def create_climate_observation(
    payload: ClimateObservationCreate, db: Session = Depends(get_db)
):
    return observation_service.create_climate_observation(db, payload)


@router.get(
    "/climate-observations/{observation_id}",
    response_model=ClimateObservationResponse,
)
def get_climate_observation(observation_id: int, db: Session = Depends(get_db)):
    return observation_service.get_climate_observation(db, observation_id)


@router.patch(
    "/climate-observations/{observation_id}",
    response_model=ClimateObservationResponse,
)
def update_climate_observation(
    observation_id: int,
    payload: ClimateObservationUpdate,
    db: Session = Depends(get_db),
):
    return observation_service.update_climate_observation(db, observation_id, payload)


@router.delete("/climate-observations/{observation_id}", status_code=204)
def delete_climate_observation(observation_id: int, db: Session = Depends(get_db)):
    observation_service.delete_climate_observation(db, observation_id)


# --- Medicine consumptions ---

@router.get(
    "/medicine-consumptions",
    response_model=PaginatedResponse[MedicineConsumptionResponse],
)
def list_medicine_consumptions(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    facility_medicine_id: int | None = None,
    facility_id: int | None = None,
    period_start_from: date | None = None,
    period_end_to: date | None = None,
    db: Session = Depends(get_db),
):
    items, total = medicine_service.list_medicine_consumptions(
        db, limit=limit, offset=offset,
        facility_medicine_id=facility_medicine_id, facility_id=facility_id,
        period_start_from=period_start_from, period_end_to=period_end_to,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "/medicine-consumptions",
    response_model=MedicineConsumptionResponse,
    status_code=201,
)
def create_medicine_consumption(
    payload: MedicineConsumptionCreate, db: Session = Depends(get_db)
):
    return medicine_service.create_medicine_consumption(db, payload)


@router.get(
    "/medicine-consumptions/{consumption_id}",
    response_model=MedicineConsumptionResponse,
)
def get_medicine_consumption(consumption_id: int, db: Session = Depends(get_db)):
    return medicine_service.get_medicine_consumption(db, consumption_id)


@router.patch(
    "/medicine-consumptions/{consumption_id}",
    response_model=MedicineConsumptionResponse,
)
def update_medicine_consumption(
    consumption_id: int,
    payload: MedicineConsumptionUpdate,
    db: Session = Depends(get_db),
):
    return medicine_service.update_medicine_consumption(
        db, consumption_id, payload
    )


@router.delete("/medicine-consumptions/{consumption_id}", status_code=204)
def delete_medicine_consumption(consumption_id: int, db: Session = Depends(get_db)):
    medicine_service.delete_medicine_consumption(db, consumption_id)
