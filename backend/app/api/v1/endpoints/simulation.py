"""Simulation scenario and run endpoints for the demo prototype."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.simulation import (
    RecommendationStatusUpdate,
    SimulationParams,
    SimulationRunCreate,
    SimulationRunResponse,
    SimulationScenarioCreate,
    SimulationScenarioResponse,
    SimulationScenarioUpdate,
)
from app.services import simulation as simulation_service

router = APIRouter(prefix="/simulation", tags=["simulation"])


# --- Scenarios ---

@router.get(
    "/scenarios",
    response_model=PaginatedResponse[SimulationScenarioResponse],
)
def list_scenarios(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    items = simulation_service.list_scenarios(db)
    total = len(items)
    return PaginatedResponse(
        items=items[offset:offset + limit], total=total,
        limit=limit, offset=offset,
    )


@router.post(
    "/scenarios",
    response_model=SimulationScenarioResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_scenario(
    payload: SimulationScenarioCreate, db: Session = Depends(get_db)
):
    return simulation_service.create_scenario(
        db, payload.name, payload.description, payload.params, payload.is_default
    )


@router.get(
    "/scenarios/{scenario_id}", response_model=SimulationScenarioResponse
)
def get_scenario(scenario_id: int, db: Session = Depends(get_db)):
    from app.services.common import get_or_404
    from app.models.simulation import SimulationScenario
    return get_or_404(db, SimulationScenario, scenario_id, "SimulationScenario")


@router.patch(
    "/scenarios/{scenario_id}", response_model=SimulationScenarioResponse
)
def update_scenario(
    scenario_id: int, payload: SimulationScenarioUpdate,
    db: Session = Depends(get_db),
):
    updates = payload.model_dump(exclude_unset=True)
    if "params" in updates and updates["params"] is not None:
        updates["params"] = SimulationParams.model_validate(
            updates["params"]
        ).model_dump(mode="json")
    return simulation_service.update_scenario(db, scenario_id, updates)


@router.delete("/scenarios/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scenario(scenario_id: int, db: Session = Depends(get_db)):
    simulation_service.delete_scenario(db, scenario_id)


# --- Runs ---

@router.post(
    "/runs",
    response_model=SimulationRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_run(payload: SimulationRunCreate, db: Session = Depends(get_db)):
    """Execute the simulation engine and persist the run."""
    return simulation_service.execute_run(
        db,
        facility_id=payload.facility_id,
        scenario_id=payload.scenario_id,
        params_override=payload.params_override,
        horizon_months=payload.horizon_months,
    )


@router.get("/runs", response_model=list[SimulationRunResponse])
def list_runs(
    facility_id: int | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Recent simulation runs (powers 'recent simulation activity')."""
    return simulation_service.list_runs(db, facility_id=facility_id, limit=limit)


@router.get("/runs/latest", response_model=SimulationRunResponse)
def latest_run(
    facility_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    """Most recent run for a facility; 404 if none exists."""
    from fastapi import HTTPException
    runs = simulation_service.list_runs(db, facility_id=facility_id, limit=1)
    if not runs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No simulation runs exist for this facility yet.",
        )
    return runs[0]


@router.post("/reset-demo", response_model=SimulationRunResponse)
def reset_demo(
    facility_id: int = Query(..., gt=0),
    horizon_months: int = Query(default=3, ge=1, le=12),
    db: Session = Depends(get_db),
):
    """Restore demo baseline: clear regenerable runs for the facility and
    execute a fresh default-scenario run. Seed data is never modified."""
    return simulation_service.reset_demo(
        db, facility_id=facility_id, horizon_months=horizon_months
    )


@router.get("/runs/{run_id}", response_model=SimulationRunResponse)
def get_run(run_id: int, db: Session = Depends(get_db)):
    return simulation_service.get_run(db, run_id)


@router.patch(
    "/runs/{run_id}/recommendations/{recommendation_id}",
    response_model=SimulationRunResponse,
)
def update_recommendation_status(
    run_id: int,
    recommendation_id: str,
    payload: RecommendationStatusUpdate,
    db: Session = Depends(get_db),
):
    """Record a human review decision (approve/reject/defer) on a recommendation."""
    return simulation_service.update_recommendation_status(
        db, run_id, recommendation_id, payload.status
    )
