"""Facility, Medicine, and FacilityMedicine CRUD endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.facility import FacilityCreate, FacilityResponse, FacilityUpdate
from app.schemas.facility_medicine import (
    FacilityMedicineCreate,
    FacilityMedicineResponse,
    FacilityMedicineUpdate,
)
from app.schemas.medicine import MedicineCreate, MedicineResponse, MedicineUpdate
from app.services import facilities as facility_service
from app.services import medicines as medicine_service

router = APIRouter(tags=["catalog"])


# --- Facilities ---

@router.get("/facilities", response_model=PaginatedResponse[FacilityResponse])
def list_facilities(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    is_active: bool | None = None,
    district: str | None = None,
    country: str | None = None,
    db: Session = Depends(get_db),
):
    items, total = facility_service.list_facilities(
        db, limit=limit, offset=offset, is_active=is_active,
        district=district, country=country,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post("/facilities", response_model=FacilityResponse, status_code=201)
def create_facility(payload: FacilityCreate, db: Session = Depends(get_db)):
    return facility_service.create_facility(db, payload)


@router.get("/facilities/{facility_id}", response_model=FacilityResponse)
def get_facility(facility_id: int, db: Session = Depends(get_db)):
    return facility_service.get_facility(db, facility_id)


@router.patch("/facilities/{facility_id}", response_model=FacilityResponse)
def update_facility(
    facility_id: int, payload: FacilityUpdate, db: Session = Depends(get_db)
):
    return facility_service.update_facility(db, facility_id, payload)


@router.delete("/facilities/{facility_id}", status_code=204)
def delete_facility(facility_id: int, db: Session = Depends(get_db)):
    facility_service.delete_facility(db, facility_id)


# --- Medicines ---

@router.get("/medicines", response_model=PaginatedResponse[MedicineResponse])
def list_medicines(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    is_active: bool | None = None,
    medicine_category: str | None = None,
    db: Session = Depends(get_db),
):
    items, total = medicine_service.list_medicines(
        db, limit=limit, offset=offset, is_active=is_active,
        medicine_category=medicine_category,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post("/medicines", response_model=MedicineResponse, status_code=201)
def create_medicine(payload: MedicineCreate, db: Session = Depends(get_db)):
    return medicine_service.create_medicine(db, payload)


@router.get("/medicines/{medicine_id}", response_model=MedicineResponse)
def get_medicine(medicine_id: int, db: Session = Depends(get_db)):
    return medicine_service.get_medicine(db, medicine_id)


@router.patch("/medicines/{medicine_id}", response_model=MedicineResponse)
def update_medicine(
    medicine_id: int, payload: MedicineUpdate, db: Session = Depends(get_db)
):
    return medicine_service.update_medicine(db, medicine_id, payload)


@router.delete("/medicines/{medicine_id}", status_code=204)
def delete_medicine(medicine_id: int, db: Session = Depends(get_db)):
    medicine_service.delete_medicine(db, medicine_id)


# --- FacilityMedicine links ---

@router.get(
    "/facility-medicines",
    response_model=PaginatedResponse[FacilityMedicineResponse],
)
def list_facility_medicines(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    facility_id: int | None = None,
    medicine_id: int | None = None,
    is_active: bool | None = None,
    db: Session = Depends(get_db),
):
    items, total = medicine_service.list_facility_medicines(
        db, limit=limit, offset=offset, facility_id=facility_id,
        medicine_id=medicine_id, is_active=is_active,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "/facility-medicines",
    response_model=FacilityMedicineResponse,
    status_code=201,
)
def create_facility_medicine(
    payload: FacilityMedicineCreate, db: Session = Depends(get_db)
):
    return medicine_service.create_facility_medicine(db, payload)


@router.get(
    "/facility-medicines/{link_id}", response_model=FacilityMedicineResponse
)
def get_facility_medicine(link_id: int, db: Session = Depends(get_db)):
    return medicine_service.get_facility_medicine(db, link_id)


@router.patch(
    "/facility-medicines/{link_id}", response_model=FacilityMedicineResponse
)
def update_facility_medicine(
    link_id: int, payload: FacilityMedicineUpdate, db: Session = Depends(get_db)
):
    return medicine_service.update_facility_medicine(db, link_id, payload)


@router.delete("/facility-medicines/{link_id}", status_code=204)
def delete_facility_medicine(link_id: int, db: Session = Depends(get_db)):
    medicine_service.delete_facility_medicine(db, link_id)
