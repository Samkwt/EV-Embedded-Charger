"""
Fault injection utilities for the SIL test framework.

Provides controlled fault injection to validate safety-critical behavior
of the charging station firmware. Supports overcurrent, ground fault,
over-temperature, communication timeout, and voltage anomaly scenarios.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .chargepoint import ChargePoint


class FaultType(Enum):
    """Types of faults that can be injected into the simulator."""

    OVERCURRENT = "OverCurrent"
    GROUND_FAULT = "GroundFault"
    OVER_TEMPERATURE = "OverTemperature"
    COMMUNICATION_TIMEOUT = "InternalError"
    VOLTAGE_ANOMALY = "UnderVoltage"
    POWER_METER_FAILURE = "PowerMeterFailure"
    CONNECTOR_LOCK_FAILURE = "ConnectorLockFailure"


# OCPP 1.6 error codes mapped to fault types
FAULT_TO_ERROR_CODE: dict[FaultType, str] = {
    FaultType.OVERCURRENT: "OverCurrentFailure",
    FaultType.GROUND_FAULT: "GroundFailure",
    FaultType.OVER_TEMPERATURE: "HighTemperature",
    FaultType.COMMUNICATION_TIMEOUT: "InternalError",
    FaultType.VOLTAGE_ANOMALY: "UnderVoltage",
    FaultType.POWER_METER_FAILURE: "PowerMeterFailure",
    FaultType.CONNECTOR_LOCK_FAILURE: "ConnectorLockFailure",
}


@dataclass
class FaultInjector:
    """Injects faults into a ChargePoint simulator for testing.

    Usage:
        injector = FaultInjector()
        injector.inject(chargepoint, FaultType.OVERCURRENT, connector_id=1)
    """

    active_faults: list[dict] = None

    def __post_init__(self):
        if self.active_faults is None:
            self.active_faults = []

    def inject(
        self,
        chargepoint: ChargePoint,
        fault_type: FaultType,
        connector_id: int = 1,
        **kwargs,
    ) -> dict:
        """Inject a fault into the charger and observe its response.

        Args:
            chargepoint: The ChargePoint simulator instance.
            fault_type: Type of fault to inject.
            connector_id: Which connector to fault (default: 1).
            **kwargs: Additional fault parameters (e.g., multiplier for overcurrent).

        Returns:
            Dictionary with fault details and charger's response.
        """
        connector = chargepoint.get_connector(connector_id)
        if connector is None:
            raise ValueError(f"Connector {connector_id} not found")

        fault_record = {
            "fault_type": fault_type.value,
            "connector_id": connector_id,
            "error_code": FAULT_TO_ERROR_CODE[fault_type],
        }

        if fault_type == FaultType.OVERCURRENT:
            multiplier = kwargs.get("multiplier", 1.5)
            connector.meter.inject_overcurrent(multiplier)
            fault_record["injected_current"] = connector.meter.current
            fault_record["max_current"] = connector.meter.max_current

        elif fault_type == FaultType.GROUND_FAULT:
            # Ground fault is detected as a current imbalance
            fault_record["residual_current_ma"] = 35.0  # >30mA triggers fault

        elif fault_type == FaultType.OVER_TEMPERATURE:
            target_temp = kwargs.get("temperature", 90.0)
            connector.meter.inject_over_temperature(target_temp)
            fault_record["temperature_c"] = connector.meter.temperature_c
            fault_record["threshold_c"] = chargepoint.thermal_limit

        elif fault_type == FaultType.COMMUNICATION_TIMEOUT:
            chargepoint._heartbeat_timeout = True
            fault_record["timeout_seconds"] = chargepoint.heartbeat_interval

        elif fault_type == FaultType.VOLTAGE_ANOMALY:
            voltage = kwargs.get("voltage", 0.0)
            connector.meter.inject_voltage_anomaly(voltage)
            fault_record["injected_voltage"] = voltage

        elif fault_type == FaultType.POWER_METER_FAILURE:
            fault_record["meter_reading"] = "NaN"

        elif fault_type == FaultType.CONNECTOR_LOCK_FAILURE:
            fault_record["lock_status"] = "Failed"

        # Trigger the charger's fault handling
        response = chargepoint.handle_fault(connector_id, fault_type)
        fault_record["charger_response"] = response

        self.active_faults.append(fault_record)
        return fault_record

    def clear_all(self) -> int:
        """Clear all active faults.

        Returns:
            Number of faults cleared.
        """
        count = len(self.active_faults)
        self.active_faults.clear()
        return count

    def get_active_faults(self) -> list[dict]:
        """Get list of currently active faults."""
        return list(self.active_faults)
