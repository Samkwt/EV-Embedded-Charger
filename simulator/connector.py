"""
Connector model for the EV charging station simulator.

Represents a physical charging connector on an EVSE, following OCPP 1.6
connector status values and lifecycle.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .meter_values import MeterValues


class ConnectorStatus(Enum):
    """OCPP 1.6 connector status values (Section 7.5).

    These represent the physical and logical state of a charging connector.
    """

    AVAILABLE = "Available"
    PREPARING = "Preparing"
    CHARGING = "Charging"
    SUSPENDED_EVSE = "SuspendedEVSE"
    SUSPENDED_EV = "SuspendedEV"
    FINISHING = "Finishing"
    RESERVED = "Reserved"
    UNAVAILABLE = "Unavailable"
    FAULTED = "Faulted"


class ConnectorType(Enum):
    """Common EV connector types."""

    TYPE_1 = "Type1"  # J1772
    TYPE_2 = "Type2"  # Mennekes
    CCS1 = "CCS1"  # Combined Charging System (NA)
    CCS2 = "CCS2"  # Combined Charging System (EU)
    CHADEMO = "CHAdeMO"


@dataclass
class Connector:
    """A single charging connector on an EVSE.

    Attributes:
        connector_id: Unique identifier (1-based, 0 = charger itself in OCPP).
        connector_type: Physical connector type.
        status: Current OCPP status.
        max_current: Maximum allowed current in amps.
        max_voltage: Nominal voltage.
        meter: Associated meter values for this connector.
        error_code: OCPP error code (NoError when healthy).
        vehicle_connected: Whether an EV is physically plugged in.
    """

    connector_id: int = 1
    connector_type: ConnectorType = ConnectorType.TYPE_2
    status: ConnectorStatus = ConnectorStatus.AVAILABLE
    max_current: float = 32.0
    max_voltage: float = 240.0
    meter: MeterValues = field(default_factory=MeterValues)
    error_code: str = "NoError"
    vehicle_connected: bool = False
    _previous_status: ConnectorStatus = field(
        default=ConnectorStatus.AVAILABLE, repr=False
    )

    def __post_init__(self):
        self.meter.max_current = self.max_current
        self.meter.max_voltage = self.max_voltage

    def set_status(self, new_status: ConnectorStatus) -> ConnectorStatus:
        """Update connector status with history tracking.

        Args:
            new_status: The new ConnectorStatus to transition to.

        Returns:
            The previous ConnectorStatus.

        Raises:
            ValueError: If the transition is invalid.
        """
        self._previous_status = self.status
        self.status = new_status
        return self._previous_status

    @property
    def previous_status(self) -> ConnectorStatus:
        """Get the previous connector status."""
        return self._previous_status

    def connect_vehicle(self) -> None:
        """Simulate plugging in an EV."""
        self.vehicle_connected = True

    def disconnect_vehicle(self) -> None:
        """Simulate unplugging an EV."""
        self.vehicle_connected = False
        self.meter.reset()

    def is_available(self) -> bool:
        """Check if the connector is ready for a new session."""
        return self.status == ConnectorStatus.AVAILABLE

    def is_charging(self) -> bool:
        """Check if the connector is actively charging."""
        return self.status == ConnectorStatus.CHARGING

    def is_faulted(self) -> bool:
        """Check if connector is in a fault state."""
        return self.status == ConnectorStatus.FAULTED

    def to_dict(self) -> dict:
        """Serialize connector state."""
        return {
            "connector_id": self.connector_id,
            "connector_type": self.connector_type.value,
            "status": self.status.value,
            "error_code": self.error_code,
            "vehicle_connected": self.vehicle_connected,
            "max_current": self.max_current,
            "max_voltage": self.max_voltage,
            "meter_values": self.meter.to_dict(),
        }
