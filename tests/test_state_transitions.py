"""
Test suite: OCPP State Transitions

Validates the charging station's state machine transitions follow
the OCPP 1.6 specification. Tests cover the normal charge lifecycle,
boot sequence, and status notification generation.
"""

import pytest

from simulator.chargepoint import ChargePoint
from simulator.connector import ConnectorStatus
from simulator.ocpp_messages import (
    BootNotificationRequest,
    BootNotificationResponse,
    RegistrationStatus,
    OCPPMessageType,
)


class TestBootNotification:
    """Tests for the BootNotification sequence (OCPP 1.6 Section 5.2)."""

    def test_boot_sends_correct_request(self, unbooted_charger: ChargePoint):
        """BootNotification request contains correct charger identity."""
        req, _ = unbooted_charger.boot()

        assert isinstance(req, BootNotificationRequest)
        assert req.charge_point_vendor == unbooted_charger.vendor
        assert req.charge_point_model == unbooted_charger.model
        assert req.firmware_version == unbooted_charger.firmware_version

    def test_boot_receives_accepted(self, unbooted_charger: ChargePoint):
        """Central system accepts the BootNotification."""
        _, resp = unbooted_charger.boot()

        assert isinstance(resp, BootNotificationResponse)
        assert resp.status == RegistrationStatus.ACCEPTED
        assert resp.interval > 0

    def test_boot_registers_charger(self, unbooted_charger: ChargePoint):
        """Charger is registered after successful boot."""
        assert not unbooted_charger.registered
        unbooted_charger.boot()
        assert unbooted_charger.registered

    def test_connectors_available_after_boot(self, unbooted_charger: ChargePoint):
        """All connectors transition to Available after boot."""
        unbooted_charger.boot()

        for conn in unbooted_charger.connectors:
            assert conn.status == ConnectorStatus.AVAILABLE

    def test_boot_generates_status_notifications(self, unbooted_charger: ChargePoint):
        """StatusNotification sent for each connector after boot."""
        unbooted_charger.boot()

        status_msgs = [
            m for m in unbooted_charger.message_log
            if m.get("action") == "StatusNotification"
        ]
        assert len(status_msgs) == unbooted_charger.num_connectors


class TestNormalChargeLifecycle:
    """Tests for the normal charging lifecycle:
    Available → Preparing → Charging → Finishing → Available
    """

    def test_full_charge_cycle(self, charger: ChargePoint):
        """Complete charge cycle transitions through all expected states."""
        connector = charger.get_connector(1)

        # Initial state: Available
        assert connector.status == ConnectorStatus.AVAILABLE

        # Start transaction → Preparing → Charging
        _, resp = charger.start_transaction(connector_id=1)
        assert connector.status == ConnectorStatus.CHARGING
        assert resp.transaction_id > 0

        # Stop transaction → Finishing → Available
        charger.stop_transaction(resp.transaction_id)
        assert connector.status == ConnectorStatus.AVAILABLE

    def test_start_transaction_returns_id(self, charger: ChargePoint):
        """StartTransaction response includes a valid transaction ID."""
        _, resp = charger.start_transaction()
        assert resp.transaction_id > 0
        assert resp.id_tag_info_status == "Accepted"

    def test_vehicle_connected_during_charge(self, charger: ChargePoint):
        """Vehicle is marked as connected during a charge session."""
        connector = charger.get_connector(1)

        assert not connector.vehicle_connected
        _, resp = charger.start_transaction()
        assert connector.vehicle_connected

        charger.stop_transaction(resp.transaction_id)
        assert not connector.vehicle_connected

    def test_status_notifications_generated(self, charger: ChargePoint):
        """StatusNotifications are sent at each state transition."""
        initial_msg_count = len(charger.message_log)

        _, resp = charger.start_transaction()
        charger.stop_transaction(resp.transaction_id)

        status_msgs = [
            m for m in charger.message_log[initial_msg_count:]
            if m.get("action") == "StatusNotification"
        ]
        # Expected: Preparing, Charging, Finishing, Available = 4 transitions
        assert len(status_msgs) == 4


class TestHeartbeat:
    """Tests for the Heartbeat mechanism (OCPP 1.6 Section 5.6)."""

    def test_heartbeat_success(self, charger: ChargePoint):
        """Normal heartbeat returns server timestamp."""
        req, resp = charger.heartbeat()
        assert resp.current_time is not None

    def test_heartbeat_logged(self, charger: ChargePoint):
        """Heartbeat messages are logged."""
        initial_count = len(charger.message_log)
        charger.heartbeat()
        assert len(charger.message_log) > initial_count
