"""Pydantic schemas for the Insight Assistant endpoint."""

from pydantic import BaseModel, Field


class InsightAskRequest(BaseModel):
    """Ask the Insight Assistant a question about a saved simulation run.

    Read-only: the request can never modify runs, inventory, or scenarios.
    """

    run_id: int = Field(gt=0)
    question: str = Field(min_length=1, max_length=2000)
    compare_run_id: int | None = Field(default=None, gt=0)


class InsightAskResponse(BaseModel):
    """Assistant reply grounded in the selected run's stored results."""

    run_id: int
    compare_run_id: int | None = None
    # "llm" = LLM-generated answer; "rules" = deterministic explainer
    # (also used as transparent fallback when the LLM is unavailable).
    mode: str = Field(pattern="^(llm|rules)$")
    answer: str
