"""SimulationScenario and SimulationRun ORM models for the demo prototype."""

from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class SimulationScenario(TimestampMixin, Base):
    """Named, reusable set of illustrative simulation parameters.

    ``params`` is a JSON object interpreted by the simulation engine. All values
    are demonstration inputs — none are validated epidemiological or clinical
    parameters.
    """

    __tablename__ = "simulation_scenarios"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    params: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    runs: Mapped[list["SimulationRun"]] = relationship(
        back_populates="scenario",
        passive_deletes=True,
    )


class SimulationRun(TimestampMixin, Base):
    """Persisted output of one simulation execution.

    ``results`` stores the full engine output (projections, demand, inventory,
    recommendations) as JSON so reports and the dashboard can render any past run.
    """

    __tablename__ = "simulation_runs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    scenario_id: Mapped[int] = mapped_column(
        ForeignKey("simulation_scenarios.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    horizon_months: Mapped[int] = mapped_column(Integer, nullable=False)
    results: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    scenario: Mapped["SimulationScenario"] = relationship(back_populates="runs")
