"""
Test suite: Boundary & Edge Cases

Validates the charging station's behavior under unexpected or edge-case
conditions: double starts, stops without sessions, plug disconnects,
power limits, and full charge cycles via the simulation API.
"""

import pytest

from simulator.chargepoint import ChargePoint
from simulator.connector import ConnectorStatus


class TestDoubleStartRejection:
    """Tests that duplicate/invalid start requests are rejected."""

    def test_double_start_same_connector(self, charger: ChargePoint):
        """Starting a session on an already-charging connector is rejected."""
        charger.start_transaction(connector_id=1)

        with pytest.raises(RuntimeError, match="cannot start transaction"):
            charger.start_transaction(connector_id=1)

    def test_start_on_faulted_connector(self, charger: ChargePoint):
        """Cannot start a session on a faulted connector."""
        connector = charger.get_connector(1)
        connector.set_status(ConnectorStatus.FAULTED)

        with pytest.raises(RuntimeError, match="cannot start transaction"):
            charger.start_transaction(connector_id=1)


class TestStopWithoutStart:
    """Tests for stop commands without active sessions."""

    def test_stop_nonexistent_transaction(self, charger: ChargePoint):
        """Stopping a non-existent transaction raises ValueError."""
        with pytest.raises(ValueError, match="does not exist"):
            charger.stop_transaction(transaction_id=999)

    def test_stop_already_stopped_transaction(self, charger: ChargePoint):
        """Stopping an already-completed transaction raises ValueError."""
        _, resp = charger.start_transaction()
        charger.stop_transaction(resp.transaction_id)

        with pytest.raises(ValueError, match="does not exist"):
            charger.stop_transaction(resp.transaction_id)


class TestPlugDisconnect:
    """Tests for mid-charge plug disconnection scenarios."""

    def test_vehicle_disconnect_tracked(self, charging_charger):
        """Vehicle connection state is properly tracked."""
        charger, txn_id = charging_charger
        connector = charger.get_connector(1)

        assert connector.vehicle_connected
        charger.stop_transaction(txn_id, reason="EVDisconnected")
        assert not connector.vehicle_connected

    def test_disconnect_clears_meter(self, charging_charger):
        """Meter values are reset after disconnect."""
        charger, txn_id = charging_charger

        # Accumulate some energy
        for _ in range(3):
            charger.get_meter_values(1, dt_seconds=60.0)

        connector = charger.get_connector(1)
        assert connector.meter.energy_kwh > 0

        charger.stop_transaction(txn_id)
        # After disconnect, meter is reset for next session
        assert connector.meter.energy_kwh == 0


class TestMaxPowerLimit:
    """Tests for power/current limiting behavior."""

    def test_current_stays_within_limit(self, charging_charger):
        """Simulated current never exceeds max_current * 1.1 (noise tolerance)."""
        charger, _ = charging_charger

        for _ in range(20):
            charger.get_meter_values(1, dt_seconds=10.0)

        connector = charger.get_connector(1)
        # Current should be within 110% of max (noise tolerance)
        assert connector.meter.current <= charger.max_current_limit * 1.1

    def test_soc_never_exceeds_100(self, charging_charger):
        """State of Charge is capped at 100%."""
        charger, _ = charging_charger

        # Simulate a very long charge
        for _ in range(1000):
            charger.get_meter_values(1, dt_seconds=600.0)

        connector = charger.get_connector(1)
        assert connector.meter.soc_percent <= 100.0


class TestSimulateChargeSession:
    """Tests for the convenience simulate_charge_session method."""

    def test_normal_session_completes(self, charger: ChargePoint):
        """simulate_charge_session runs a full session and returns summary."""
        result = charger.simulate_charge_session(steps=5, dt_seconds=60.0)

        assert result["status"] == "COMPLETED"
        assert result["steps_completed"] == 5
        assert result["energy_delivered_wh"] > 0
        assert len(result["meter_readings"]) == 5

    def test_session_auto_boots_if_needed(self):
        """simulate_charge_session will auto-boot an unregistered charger."""
        charger = ChargePoint()
        assert not charger.registered

        result = charger.simulate_charge_session(steps=3)

        assert charger.registered
        assert result["status"] == "COMPLETED"

    def test_session_detects_fault_during_charge(self, charger: ChargePoint):
        """Session stops early if a safety fault is detected mid-charge."""
        # Set a very low thermal limit so it triggers during charging
        charger.thermal_limit = 25.5  # Just above ambient

        result = charger.simulate_charge_session(steps=50, dt_seconds=60.0)

        # Should have faulted before completing all 50 steps
        assert result["status"] == "FAULTED"
        assert result["steps_completed"] < 50


class TestOCPPMessageSerialization:
    """Tests for OCPP message serialization format."""

    def test_message_log_captures_all(self, charger: ChargePoint):
        """All OCPP messages are captured in the message log."""
        initial = len(charger.message_log)

        charger.heartbeat()
        _, resp = charger.start_transaction()
        charger.get_meter_values(1)
        charger.stop_transaction(resp.transaction_id)

        # Should have logged multiple messages
        assert len(charger.message_log) > initial

    def test_messages_have_timestamps(self, charger: ChargePoint):
        """All logged messages include ISO format timestamps."""
        charger.heartbeat()

        for msg in charger.message_log:
            assert "timestamp" in msg

    def test_message_unique_ids(self, charger: ChargePoint):
        """Each message has a unique ID."""
        charger.heartbeat()
        charger.heartbeat()

        # Get heartbeat messages
        heartbeats = [
            m for m in charger.message_log
            if m.get("action") == "Heartbeat"
        ]

        if len(heartbeats) >= 2:
            ids = [m["unique_id"] for m in heartbeats]
            assert len(ids) == len(set(ids))  # All unique
