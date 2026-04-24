"""
Test suite: Fault Injection & Safety-Critical Behavior

Validates that the charging station correctly detects and handles
fault conditions including overcurrent, ground faults, thermal shutdown,
and communication timeouts. These tests are critical for ensuring
passenger and equipment safety.
"""

import pytest

from simulator.chargepoint import ChargePoint
from simulator.connector import ConnectorStatus
from simulator.fault_injector import FaultInjector, FaultType


class TestOvercurrentProtection:
    """Tests for overcurrent fault detection and response."""

    def test_overcurrent_triggers_fault(
        self, charging_charger: tuple[ChargePoint, int], fault_injector: FaultInjector
    ):
        """Injecting overcurrent transitions charger to Faulted state."""
        charger, txn_id = charging_charger
        connector = charger.get_connector(1)

        result = fault_injector.inject(charger, FaultType.OVERCURRENT, connector_id=1)

        assert connector.status == ConnectorStatus.FAULTED
        assert connector.error_code == "OverCurrentFailure"
        assert result["charger_response"]["transaction_stopped"]

    def test_overcurrent_stops_active_transaction(
        self, charging_charger: tuple[ChargePoint, int], fault_injector: FaultInjector
    ):
        """Active transaction is terminated when overcurrent is detected."""
        charger, txn_id = charging_charger

        fault_injector.inject(charger, FaultType.OVERCURRENT)

        # Transaction should no longer be active
        assert charger.get_active_transaction(1) is None

    def test_safety_check_detects_overcurrent(self, charging_charger):
        """check_safety_limits detects when current exceeds maximum."""
        charger, _ = charging_charger
        connector = charger.get_connector(1)

        # Force current above limit
        connector.meter.current = charger.max_current_limit * 1.5
        fault = charger.check_safety_limits(1)

        assert fault == FaultType.OVERCURRENT


class TestGroundFaultDetection:
    """Tests for ground fault (GFCI) detection and response."""

    def test_ground_fault_triggers_faulted(
        self, charging_charger: tuple[ChargePoint, int], fault_injector: FaultInjector
    ):
        """Ground fault detection transitions to Faulted with correct error code."""
        charger, _ = charging_charger
        connector = charger.get_connector(1)

        result = fault_injector.inject(charger, FaultType.GROUND_FAULT)

        assert connector.status == ConnectorStatus.FAULTED
        assert connector.error_code == "GroundFailure"

    def test_ground_fault_emergency_stops_session(
        self, charging_charger: tuple[ChargePoint, int], fault_injector: FaultInjector
    ):
        """Ground fault triggers EmergencyStop on active session."""
        charger, _ = charging_charger

        result = fault_injector.inject(charger, FaultType.GROUND_FAULT)

        assert result["charger_response"]["transaction_stopped"]
        assert charger.get_active_transaction(1) is None


class TestThermalShutdown:
    """Tests for over-temperature protection."""

    def test_over_temperature_triggers_fault(
        self, charging_charger: tuple[ChargePoint, int], fault_injector: FaultInjector
    ):
        """Temperature exceeding thermal limit triggers Faulted state."""
        charger, _ = charging_charger
        connector = charger.get_connector(1)

        fault_injector.inject(
            charger, FaultType.OVER_TEMPERATURE, temperature=95.0
        )

        assert connector.status == ConnectorStatus.FAULTED
        assert connector.error_code == "HighTemperature"

    def test_safety_check_detects_over_temperature(self, charging_charger):
        """check_safety_limits detects temperature above thermal limit."""
        charger, _ = charging_charger
        connector = charger.get_connector(1)

        connector.meter.temperature_c = 90.0  # Above 85°C limit
        fault = charger.check_safety_limits(1)

        assert fault == FaultType.OVER_TEMPERATURE


class TestCommunicationTimeout:
    """Tests for heartbeat/communication timeout handling."""

    def test_heartbeat_timeout_raises_error(self, charger: ChargePoint):
        """Communication timeout prevents heartbeat from completing."""
        charger._heartbeat_timeout = True

        with pytest.raises(RuntimeError, match="Communication timeout"):
            charger.heartbeat()

    def test_safety_check_detects_timeout(self, charger: ChargePoint):
        """check_safety_limits detects heartbeat timeout condition."""
        charger._heartbeat_timeout = True
        fault = charger.check_safety_limits(1)

        assert fault == FaultType.COMMUNICATION_TIMEOUT


class TestFaultRecovery:
    """Tests for recovering from fault states."""

    def test_soft_reset_clears_fault(
        self, charging_charger: tuple[ChargePoint, int], fault_injector: FaultInjector
    ):
        """Soft reset recovers charger from Faulted to Available."""
        charger, _ = charging_charger
        connector = charger.get_connector(1)

        # Inject fault
        fault_injector.inject(charger, FaultType.OVERCURRENT)
        assert connector.status == ConnectorStatus.FAULTED

        # Reset
        charger.reset()
        assert connector.status == ConnectorStatus.AVAILABLE
        assert connector.error_code == "NoError"

    def test_hard_reset_reinitializes(
        self, charging_charger: tuple[ChargePoint, int], fault_injector: FaultInjector
    ):
        """Hard reset fully reinitializes the charger."""
        charger, _ = charging_charger

        fault_injector.inject(charger, FaultType.GROUND_FAULT)

        from simulator.ocpp_messages import ResetType
        charger.reset(reset_type=ResetType.HARD)

        assert charger.registered  # Re-registered after hard reset
        connector = charger.get_connector(1)
        assert connector.status == ConnectorStatus.AVAILABLE
        assert connector.error_code == "NoError"

    def test_fault_injector_tracks_active_faults(self, fault_injector: FaultInjector):
        """FaultInjector maintains list of active faults."""
        assert len(fault_injector.get_active_faults()) == 0

        charger = ChargePoint()
        charger.boot()
        charger.start_transaction()

        fault_injector.inject(charger, FaultType.OVERCURRENT)
        assert len(fault_injector.get_active_faults()) == 1

        cleared = fault_injector.clear_all()
        assert cleared == 1
        assert len(fault_injector.get_active_faults()) == 0
