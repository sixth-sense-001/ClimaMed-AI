"""ORM model registry for ClimaMed AI domain entities."""

from app.models.climate import ClimateObservation
from app.models.disease import DiseaseObservation
from app.models.enums import DeliveryStatus, MovementType
from app.models.facility import Facility
from app.models.inventory import Delivery, DeliveryItem, InventoryBatch, StockMovement
from app.models.medicine import FacilityMedicine, Medicine, MedicineConsumption
from app.models.simulation import SimulationRun, SimulationScenario

__all__ = [
    "ClimateObservation",
    "Delivery",
    "DeliveryItem",
    "DeliveryStatus",
    "DiseaseObservation",
    "Facility",
    "FacilityMedicine",
    "InventoryBatch",
    "Medicine",
    "MedicineConsumption",
    "MovementType",
    "SimulationRun",
    "SimulationScenario",
    "StockMovement",
]
