"""ClimateObservation ORM model."""

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.facility import Facility


class ClimateObservation(TimestampMixin, Base):
    """Historical meteorological observation associated with a pilot facility."""

    __tablename__ = "climate_observations"
    __table_args__ = (
        CheckConstraint(
            "rainfall_mm IS NULL OR rainfall_mm >= 0.0",
            name="rainfall_non_negative",
        ),
        CheckConstraint(
            "mean_temperature_c IS NULL OR "
            "(mean_temperature_c >= -50.0 AND mean_temperature_c <= 60.0)",
            name="temperature_physical_range",
        ),
        CheckConstraint(
            "relative_humidity_pct IS NULL OR "
            "(relative_humidity_pct >= 0.0 AND relative_humidity_pct <= 100.0)",
            name="humidity_pct_range",
        ),
        UniqueConstraint("facility_id", "observed_on", name="facility_observed_on"),
        Index("ix_climate_obs_facility_observed_on", "facility_id", "observed_on"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    observed_on: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    rainfall_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    mean_temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    relative_humidity_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_source: Mapped[str | None] = mapped_column(String(160), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    facility: Mapped["Facility"] = relationship(back_populates="climate_observations")
