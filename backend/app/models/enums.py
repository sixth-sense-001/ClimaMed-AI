"""Domain enumerations for ClimaMed AI inventory and delivery records."""

from enum import Enum


class MovementType(str, Enum):
    """Supported inventory stock movement types.

    Quantities stored on StockMovement are always positive magnitudes; the
    movement_type defines the operational meaning and direction of the change.
    """

    RECEIPT = "receipt"
    DISPENSE = "dispense"
    ADJUSTMENT = "adjustment"
    EXPIRY = "expiry"
    TRANSFER = "transfer"


class DeliveryStatus(str, Enum):
    """Lifecycle statuses for facility medicine deliveries."""

    PENDING = "pending"
    PARTIALLY_RECEIVED = "partially_received"
    RECEIVED = "received"
    CANCELLED = "cancelled"
