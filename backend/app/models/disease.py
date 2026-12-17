"""DiseaseObservation ORM model."""

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.facility import Facility


class DiseaseObservation(TimestampMixin, Base):
    """Historical disease surveillance observation for a pilot facility."""

    __tablename__ = "disease_observations"
    __table_args__ = (
        CheckConstraint(
            "length(trim(disease_code)) > 0", name="disease_code_non_blank"
        ),
        CheckConstraint(
            "length(trim(disease_name)) > 0", name="disease_name_non_blank"
        ),
        CheckConstraint("reported_cases >= 0", name="reported_cases_non_negative"),
        CheckConstraint("period_end >= period_start", name="period_order"),
        UniqueConstraint(
            "facility_id",
            "disease_code",
            "period_start",
            "period_end",
            name="facility_disease_period",
        ),
        Index(
            "ix_disease_obs_facility_disease_period",
            "facility_id",
            "disease_code",
            "period_start",
            "period_end",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    disease_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    disease_name: Mapped[str] = mapped_column(String(160), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    period_end: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    reported_cases: Mapped[int] = mapped_column(Integer, nullable=False)
    data_source: Mapped[str | None] = mapped_column(String(160), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    facility: Mapped["Facility"] = relationship(back_populates="disease_observations")
