"""Insight Assistant endpoint — explains saved simulation runs."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.insight import InsightAskRequest, InsightAskResponse
from app.services import insight as insight_service
from app.services import simulation as simulation_service

router = APIRouter(prefix="/insights", tags=["insights"])


@router.post("/ask", response_model=InsightAskResponse)
def ask_insight(
    payload: InsightAskRequest, db: Session = Depends(get_db)
) -> InsightAskResponse:
    """Answer a question about a persisted run using only its stored results.

    Read-only: this endpoint never executes simulations or mutates inventory,
    recommendations, or scenario state.
    """
    if payload.compare_run_id is not None and payload.compare_run_id == payload.run_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="compare_run_id must differ from run_id.",
        )
    # Validate runs exist before answering (404 for unknown ids).
    simulation_service.get_run(db, payload.run_id)
    if payload.compare_run_id is not None:
        simulation_service.get_run(db, payload.compare_run_id)
    result = insight_service.answer_question(
        db,
        run_id=payload.run_id,
        question=payload.question,
        compare_run_id=payload.compare_run_id,
    )
    return InsightAskResponse(**result)
