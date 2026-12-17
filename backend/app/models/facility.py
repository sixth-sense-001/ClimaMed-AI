"""Facility ORM model."""

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Float, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.climate import ClimateObservation
    from app.models.disease import DiseaseObservation
    from app.models.inventory import Delivery
    from app.models.medicine import FacilityMedicine


class Facility(TimestampMixin, Base):
    """Healthcare facility participating in the ClimaMed AI pilot."""

    __tablename__ = "facilities"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="name_non_blank"),
        CheckConstraint(
            "length(trim(facility_code)) > 0", name="facility_code_non_blank"
        ),
        CheckConstraint("length(trim(district)) > 0", name="district_non_blank"),
        CheckConstraint(
            "length(trim(province_or_region)) > 0", name="province_non_blank"
        ),
        CheckConstraint("length(trim(country)) > 0", name="country_non_blank"),
        CheckConstraint(
            "length(trim(facility_type)) > 0", name="facility_type_non_blank"
        ),
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name="latitude_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name="longitude_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    facility_code: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    district: Mapped[str] = mapped_column(String(120), nullable=False)
    province_or_region: Mapped[str] = mapped_column(String(120), nullable=False)
    country: Mapped[str] = mapped_column(String(120), nullable=False)
    facility_type: Mapped[str] = mapped_column(String(80), nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    disease_observations: Mapped[list["DiseaseObservation"]] = relationship(
        back_populates="facility",
        passive_deletes=True,
    )
    climate_observations: Mapped[list["ClimateObservation"]] = relationship(
        back_populates="facility",
        passive_deletes=True,
    )
    facility_medicines: Mapped[list["FacilityMedicine"]] = relationship(
        back_populates="facility",
        passive_deletes=True,
    )
    deliveries: Mapped[list["Delivery"]] = relationship(
        back_populates="facility",
        passive_deletes=True,
    )
