"""
ChargePoint simulator — main EVSE (Electric Vehicle Supply Equipment) controller.

Implements the OCPP 1.6 charging station state machine with support for:
- Normal charge cycles (Available → Preparing → Charging → Finishing → Available)
- Fault detection and handling (overcurrent, thermal, ground fault, etc.)
- Transaction management (start/stop with meter tracking)
- Remote commands (RemoteStart, RemoteStop, Reset)
- OCPP message generation for all state transitions

This is a Software-in-the-Loop (SIL) simulator — no physical hardware required.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .connector import Connector, ConnectorStatus
from .fault_injector import FaultType, FAULT_TO_ERROR_CODE
from .meter_values import MeterValues
from .ocpp_messages import (
    BootNotificationRequest,
    BootNotificationResponse,
    HeartbeatRequest,
    HeartbeatResponse,
    MeterValuesRequest,
    RegistrationStatus,
    ResetRequest,
    ResetResponse,
    ResetType,
    StartTransactionRequest,
    StartTransactionResponse,
    StatusNotificationRequest,
    StopTransactionRequest,
    StopTransactionResponse,
)


@dataclass
class ChargePoint:
    """Simulated OCPP 1.6 Charge Point (charging station).

    Models a complete EV charging station with one or more connectors,
    OCPP message handling, and safety protection logic.

    Attributes:
        charge_point_id: Unique identifier for this charger.
        vendor: Manufacturer name.
        model: Hardware model designation.
        serial_number: Unique serial number.
        firmware_version: Current firmware version string.
        num_connectors: Number of charging connectors.
        heartbeat_interval: Seconds between heartbeat messages.
        max_current_limit: Maximum current (A) before overcurrent fault.
        thermal_limit: Maximum temperature (°C) before thermal shutdown.
        registered: Whether BootNotification has been accepted.
        message_log: History of all OCPP messages sent/received.
    """

    charge_point_id: str = "CP-001"
    vendor: str = "SIL_Simulator"
    model: str = "EVSE-SIM-001"
    serial_number: str = "SN-00001"
    firmware_version: str = "1.0.0"
    num_connectors: int = 1
    heartbeat_interval: int = 300
    max_current_limit: float = 32.0
    thermal_limit: float = 85.0
    registered: bool = False

    # Internal state
    connectors: list[Connector] = field(default_factory=list)
    _transaction_counter: int = field(default=0, repr=False)
    _active_transactions: dict[int, dict] = field(default_factory=dict, repr=False)
    _heartbeat_timeout: bool = field(default=False, repr=False)
    message_log: list[dict] = field(default_factory=list, repr=False)

    def __post_init__(self):
        """Initialize connectors if not already provided."""
        if not self.connectors:
            for i in range(1, self.num_connectors + 1):
                self.connectors.append(
                    Connector(
                        connector_id=i,
                        max_current=self.max_current_limit,
                    )
                )

    # ------------------------------------------------------------------
    # Connector access
    # ------------------------------------------------------------------

    def get_connector(self, connector_id: int) -> Connector | None:
        """Get a connector by its ID.

        Args:
            connector_id: 1-based connector identifier.

        Returns:
            Connector instance or None if not found.
        """
        for conn in self.connectors:
            if conn.connector_id == connector_id:
                return conn
        return None

    # ------------------------------------------------------------------
    # OCPP Lifecycle: BootNotification
    # ------------------------------------------------------------------

    def boot(self) -> tuple[BootNotificationRequest, BootNotificationResponse]:
        """Perform the boot sequence — sends BootNotification and processes response.

        Returns:
            Tuple of (request, response) OCPP messages.
        """
        request = BootNotificationRequest(
            charge_point_vendor=self.vendor,
            charge_point_model=self.model,
            charge_point_serial_number=self.serial_number,
            firmware_version=self.firmware_version,
        )

        response = BootNotificationResponse(
            status=RegistrationStatus.ACCEPTED,
            interval=self.heartbeat_interval,
        )

        self.registered = True
        self._log_message(request, response)

        # Set all connectors to Available after successful boot
        for conn in self.connectors:
            conn.set_status(ConnectorStatus.AVAILABLE)
            self._send_status_notification(conn)

        return request, response

    # ------------------------------------------------------------------
    # OCPP Lifecycle: Heartbeat
    # ------------------------------------------------------------------

    def heartbeat(self) -> tuple[HeartbeatRequest, HeartbeatResponse]:
        """Send a heartbeat message.

        Returns:
            Tuple of (request, response) OCPP messages.

        Raises:
            RuntimeError: If there's a communication timeout (simulated fault).
        """
        if self._heartbeat_timeout:
            raise RuntimeError("Communication timeout — no heartbeat response received")

        request = HeartbeatRequest()
        response = HeartbeatResponse()
        self._log_message(request, response)
        return request, response

    # ------------------------------------------------------------------
    # Charging Transactions
    # ------------------------------------------------------------------

    def start_transaction(
        self, connector_id: int = 1, id_tag: str = "RFID-001"
    ) -> tuple[StartTransactionRequest, StartTransactionResponse]:
        """Start a charging transaction on a connector.

        Transitions: Available → Preparing → Charging

        Args:
            connector_id: Which connector to start charging on.
            id_tag: RFID/authentication tag ID.

        Returns:
            Tuple of (request, response) OCPP messages.

        Raises:
            ValueError: If connector doesn't exist.
            RuntimeError: If connector is not available or charger not registered.
        """
        if not self.registered:
            raise RuntimeError("ChargePoint not registered — call boot() first")

        connector = self.get_connector(connector_id)
        if connector is None:
            raise ValueError(f"Connector {connector_id} does not exist")

        if not connector.is_available():
            raise RuntimeError(
                f"Connector {connector_id} is {connector.status.value}, "
                "cannot start transaction"
            )

        # Transition: Available → Preparing
        connector.set_status(ConnectorStatus.PREPARING)
        connector.connect_vehicle()
        self._send_status_notification(connector)

        # Transition: Preparing → Charging
        connector.set_status(ConnectorStatus.CHARGING)
        self._send_status_notification(connector)

        # Generate transaction ID
        self._transaction_counter += 1
        transaction_id = self._transaction_counter

        request = StartTransactionRequest(
            connector_id=connector_id,
            id_tag=id_tag,
            meter_start=int(connector.meter.energy_kwh * 1000),  # Convert to Wh
        )

        response = StartTransactionResponse(
            transaction_id=transaction_id,
            id_tag_info_status="Accepted",
        )

        # Track active transaction
        self._active_transactions[transaction_id] = {
            "connector_id": connector_id,
            "id_tag": id_tag,
            "meter_start_wh": int(connector.meter.energy_kwh * 1000),
            "start_time": datetime.now(timezone.utc),
        }

        self._log_message(request, response)
        return request, response

    def stop_transaction(
        self, transaction_id: int, reason: str = "Local"
    ) -> tuple[StopTransactionRequest, StopTransactionResponse]:
        """Stop a charging transaction.

        Transitions: Charging → Finishing → Available

        Args:
            transaction_id: The transaction ID to stop.
            reason: Stop reason (Local, Remote, EmergencyStop, EVDisconnected, etc.)

        Returns:
            Tuple of (request, response) OCPP messages.

        Raises:
            ValueError: If transaction doesn't exist.
        """
        if transaction_id not in self._active_transactions:
            raise ValueError(f"Transaction {transaction_id} does not exist")

        txn = self._active_transactions[transaction_id]
        connector = self.get_connector(txn["connector_id"])

        # Transition: Charging → Finishing
        connector.set_status(ConnectorStatus.FINISHING)
        self._send_status_notification(connector)

        meter_stop_wh = int(connector.meter.energy_kwh * 1000)

        request = StopTransactionRequest(
            transaction_id=transaction_id,
            meter_stop=meter_stop_wh,
            reason=reason,
            id_tag=txn["id_tag"],
        )

        response = StopTransactionResponse(id_tag_info_status="Accepted")

        # Transition: Finishing → Available
        connector.disconnect_vehicle()
        connector.set_status(ConnectorStatus.AVAILABLE)
        self._send_status_notification(connector)

        # Clean up
        del self._active_transactions[transaction_id]

        self._log_message(request, response)
        return request, response

    def get_active_transaction(self, connector_id: int) -> dict | None:
        """Get the active transaction on a connector, if any."""
        for txn_id, txn in self._active_transactions.items():
            if txn["connector_id"] == connector_id:
                return {"transaction_id": txn_id, **txn}
        return None

    # ------------------------------------------------------------------
    # Remote Commands
    # ------------------------------------------------------------------

    def remote_start(
        self, connector_id: int = 1, id_tag: str = "REMOTE-001"
    ) -> tuple[StartTransactionRequest, StartTransactionResponse]:
        """Handle RemoteStartTransaction from the central system.

        Args:
            connector_id: Which connector to start.
            id_tag: Authorization tag from central system.

        Returns:
            Tuple of (request, response) OCPP messages.
        """
        return self.start_transaction(connector_id, id_tag)

    def remote_stop(
        self, transaction_id: int
    ) -> tuple[StopTransactionRequest, StopTransactionResponse]:
        """Handle RemoteStopTransaction from the central system.

        Args:
            transaction_id: Transaction to stop.

        Returns:
            Tuple of (request, response) OCPP messages.
        """
        return self.stop_transaction(transaction_id, reason="Remote")

    # ------------------------------------------------------------------
    # Meter Values
    # ------------------------------------------------------------------

    def get_meter_values(
        self, connector_id: int = 1, dt_seconds: float = 1.0
    ) -> MeterValuesRequest:
        """Advance simulation and get current meter readings.

        Args:
            connector_id: Which connector to read.
            dt_seconds: Time step for simulation advancement.

        Returns:
            MeterValuesRequest OCPP message with current readings.
        """
        connector = self.get_connector(connector_id)
        if connector is None:
            raise ValueError(f"Connector {connector_id} does not exist")

        meter_data = connector.meter.step(dt_seconds)
        txn = self.get_active_transaction(connector_id)

        msg = MeterValuesRequest(
            connector_id=connector_id,
            transaction_id=txn["transaction_id"] if txn else None,
            meter_values=[meter_data],
        )

        self._log_message(msg)
        return msg

    # ------------------------------------------------------------------
    # Fault Handling
    # ------------------------------------------------------------------

    def handle_fault(
        self, connector_id: int, fault_type: FaultType
    ) -> dict[str, Any]:
        """Process a detected fault — transition to Faulted state.

        This is the charger's safety response to a fault condition.
        In a real charger, this would trigger hardware protection circuits.

        Args:
            connector_id: Affected connector.
            fault_type: The type of fault detected.

        Returns:
            Dictionary describing the charger's response to the fault.
        """
        connector = self.get_connector(connector_id)
        if connector is None:
            raise ValueError(f"Connector {connector_id} does not exist")

        previous_status = connector.status

        # Stop any active transaction on this connector
        txn = self.get_active_transaction(connector_id)
        if txn:
            self.stop_transaction(txn["transaction_id"], reason="EmergencyStop")

        # Transition to Faulted
        connector.set_status(ConnectorStatus.FAULTED)
        connector.error_code = FAULT_TO_ERROR_CODE[fault_type]
        self._send_status_notification(connector)

        response = {
            "action": "FaultDetected",
            "connector_id": connector_id,
            "fault_type": fault_type.value,
            "error_code": connector.error_code,
            "previous_status": previous_status.value,
            "current_status": ConnectorStatus.FAULTED.value,
            "transaction_stopped": txn is not None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        return response

    def check_safety_limits(self, connector_id: int = 1) -> FaultType | None:
        """Check if any safety limits are exceeded on a connector.

        Args:
            connector_id: Which connector to check.

        Returns:
            FaultType if a limit is exceeded, None if all clear.
        """
        connector = self.get_connector(connector_id)
        if connector is None:
            return None

        meter = connector.meter

        # Check overcurrent
        if meter.current > self.max_current_limit:
            return FaultType.OVERCURRENT

        # Check thermal limit
        if meter.temperature_c > self.thermal_limit:
            return FaultType.OVER_TEMPERATURE

        # Check voltage (undervoltage / loss)
        if connector.is_charging() and meter.voltage < 100.0:
            return FaultType.VOLTAGE_ANOMALY

        # Check heartbeat timeout
        if self._heartbeat_timeout:
            return FaultType.COMMUNICATION_TIMEOUT

        return None

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------

    def reset(
        self, reset_type: ResetType = ResetType.SOFT
    ) -> tuple[ResetRequest, ResetResponse]:
        """Perform a reset of the charging station.

        Soft reset: Stop active transactions, return to Available.
        Hard reset: Full reinitialization.

        Args:
            reset_type: Soft or Hard reset.

        Returns:
            Tuple of (request, response) OCPP messages.
        """
        request = ResetRequest(reset_type=reset_type)

        # Stop all active transactions
        active_txns = list(self._active_transactions.keys())
        for txn_id in active_txns:
            self.stop_transaction(txn_id, reason="Reboot")

        if reset_type == ResetType.HARD:
            # Full reinitialization
            self.registered = False
            self.message_log.clear()
            self._heartbeat_timeout = False

            for conn in self.connectors:
                conn.meter.reset()
                conn.error_code = "NoError"
                conn.set_status(ConnectorStatus.UNAVAILABLE)

            # Re-boot
            self.boot()
        else:
            # Soft reset: clear faults, return to Available
            self._heartbeat_timeout = False
            for conn in self.connectors:
                conn.error_code = "NoError"
                conn.meter.reset()
                conn.set_status(ConnectorStatus.AVAILABLE)
                self._send_status_notification(conn)

        response = ResetResponse(status="Accepted")
        self._log_message(request, response)
        return request, response

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _send_status_notification(self, connector: Connector) -> StatusNotificationRequest:
        """Generate and log a StatusNotification for a connector.

        Args:
            connector: The connector whose status changed.

        Returns:
            StatusNotificationRequest message.
        """
        msg = StatusNotificationRequest(
            connector_id=connector.connector_id,
            status=connector.status.value,
            error_code=connector.error_code,
        )
        self.message_log.append(msg.to_dict())
        return msg

    def _log_message(self, *messages) -> None:
        """Log one or more OCPP messages."""
        for msg in messages:
            if msg is not None:
                self.message_log.append(msg.to_dict())

    # ------------------------------------------------------------------
    # Simulation convenience
    # ------------------------------------------------------------------

    def simulate_charge_session(
        self,
        connector_id: int = 1,
        steps: int = 10,
        dt_seconds: float = 60.0,
        id_tag: str = "RFID-001",
    ) -> dict[str, Any]:
        """Run a complete charge session simulation.

        Convenience method that performs boot → start → charge → stop.

        Args:
            connector_id: Which connector to use.
            steps: Number of meter value steps to simulate.
            dt_seconds: Time per step in seconds.
            id_tag: Authentication tag.

        Returns:
            Dictionary with session summary including all meter readings.
        """
        if not self.registered:
            self.boot()

        _, start_resp = self.start_transaction(connector_id, id_tag)
        txn_id = start_resp.transaction_id

        meter_readings = []
        for _ in range(steps):
            mv = self.get_meter_values(connector_id, dt_seconds)
            meter_readings.append(mv.meter_values[0])

            # Check safety limits during charging
            fault = self.check_safety_limits(connector_id)
            if fault:
                self.handle_fault(connector_id, fault)
                return {
                    "transaction_id": txn_id,
                    "status": "FAULTED",
                    "fault_type": fault.value,
                    "steps_completed": len(meter_readings),
                    "meter_readings": meter_readings,
                }

        stop_req, _ = self.stop_transaction(txn_id)

        connector = self.get_connector(connector_id)
        return {
            "transaction_id": txn_id,
            "status": "COMPLETED",
            "steps_completed": steps,
            "energy_delivered_wh": stop_req.meter_stop,
            "meter_readings": meter_readings,
        }
