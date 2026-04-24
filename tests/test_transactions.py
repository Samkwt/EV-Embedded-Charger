"""
Test suite: Transaction Management

Validates Start/Stop transaction lifecycle, remote control commands,
meter value reporting during active sessions, and multi-connector behavior.
"""

import pytest

from simulator.chargepoint import ChargePoint
from simulator.connector import ConnectorStatus
from simulator.ocpp_messages import ResetType


class TestStartTransaction:
    """Tests for StartTransaction (OCPP 1.6 Section 5.14)."""

    def test_start_returns_transaction_id(self, charger: ChargePoint):
        """StartTransaction returns a valid, positive transaction ID."""
        _, resp = charger.start_transaction()
        assert resp.transaction_id > 0

    def test_start_records_meter_start(self, charger: ChargePoint):
        """StartTransaction records the initial meter reading."""
        req, _ = charger.start_transaction()
        assert req.meter_start == 0  # Fresh connector starts at 0

    def test_start_requires_boot(self, unbooted_charger: ChargePoint):
        """StartTransaction fails if charger hasn't booted."""
        with pytest.raises(RuntimeError, match="not registered"):
            unbooted_charger.start_transaction()

    def test_start_on_unavailable_connector_fails(self, charger: ChargePoint):
        """Cannot start transaction on a connector that's not Available."""
        charger.start_transaction()  # First one succeeds

        with pytest.raises(RuntimeError, match="cannot start transaction"):
            charger.start_transaction()  # Same connector, already charging


class TestStopTransaction:
    """Tests for StopTransaction (OCPP 1.6 Section 5.16)."""

    def test_stop_returns_accepted(self, charging_charger):
        """StopTransaction returns Accepted status."""
        charger, txn_id = charging_charger
        _, resp = charger.stop_transaction(txn_id)
        assert resp.id_tag_info_status == "Accepted"

    def test_stop_records_meter_stop(self, charging_charger):
        """StopTransaction records the final meter reading."""
        charger, txn_id = charging_charger

        # Simulate some charging
        for _ in range(5):
            charger.get_meter_values(1, dt_seconds=60.0)

        req, _ = charger.stop_transaction(txn_id)
        assert req.meter_stop > 0  # Energy was delivered

    def test_stop_nonexistent_transaction_fails(self, charger: ChargePoint):
        """StopTransaction with invalid ID raises error."""
        with pytest.raises(ValueError, match="does not exist"):
            charger.stop_transaction(9999)

    def test_stop_returns_connector_to_available(self, charging_charger):
        """Connector returns to Available after transaction stops."""
        charger, txn_id = charging_charger
        connector = charger.get_connector(1)

        assert connector.status == ConnectorStatus.CHARGING
        charger.stop_transaction(txn_id)
        assert connector.status == ConnectorStatus.AVAILABLE


class TestRemoteCommands:
    """Tests for RemoteStart/RemoteStop (OCPP 1.6 Section 5.10/5.11)."""

    def test_remote_start(self, charger: ChargePoint):
        """Remote start initiates a charging session."""
        _, resp = charger.remote_start(connector_id=1, id_tag="REMOTE-001")

        connector = charger.get_connector(1)
        assert connector.status == ConnectorStatus.CHARGING
        assert resp.transaction_id > 0

    def test_remote_stop(self, charger: ChargePoint):
        """Remote stop terminates an active session."""
        _, start_resp = charger.remote_start()
        charger.remote_stop(start_resp.transaction_id)

        connector = charger.get_connector(1)
        assert connector.status == ConnectorStatus.AVAILABLE


class TestMeterValues:
    """Tests for MeterValues reporting (OCPP 1.6 Section 5.9)."""

    def test_meter_values_during_charge(self, charging_charger):
        """MeterValues are reported with active transaction ID."""
        charger, txn_id = charging_charger
        mv = charger.get_meter_values(connector_id=1, dt_seconds=60.0)

        assert mv.transaction_id == txn_id
        assert len(mv.meter_values) > 0

    def test_meter_values_contain_required_measurands(self, charging_charger):
        """MeterValues include voltage, current, power, energy, temperature, SoC."""
        charger, _ = charging_charger
        mv = charger.get_meter_values(connector_id=1)

        measurands = {
            sv["measurand"] for sv in mv.meter_values[0]["sampled_value"]
        }
        required = {"Voltage", "Current.Import", "Power.Active.Import",
                     "Energy.Active.Import.Register", "Temperature", "SoC"}

        assert required.issubset(measurands)

    def test_energy_accumulates_over_time(self, charging_charger):
        """Energy reading increases with each meter step."""
        charger, _ = charging_charger

        readings = []
        for _ in range(5):
            mv = charger.get_meter_values(1, dt_seconds=60.0)
            energy = next(
                sv for sv in mv.meter_values[0]["sampled_value"]
                if sv["measurand"] == "Energy.Active.Import.Register"
            )
            readings.append(float(energy["value"]))

        # Energy should monotonically increase
        for i in range(1, len(readings)):
            assert readings[i] > readings[i - 1]

    def test_invalid_connector_raises_error(self, charger: ChargePoint):
        """MeterValues for non-existent connector raises ValueError."""
        with pytest.raises(ValueError, match="does not exist"):
            charger.get_meter_values(connector_id=99)


class TestMultiConnector:
    """Tests for chargers with multiple connectors."""

    def test_independent_connector_sessions(self, multi_connector_charger: ChargePoint):
        """Each connector can have its own independent transaction."""
        charger = multi_connector_charger

        _, resp1 = charger.start_transaction(connector_id=1)
        _, resp2 = charger.start_transaction(connector_id=2)

        assert resp1.transaction_id != resp2.transaction_id

        conn1 = charger.get_connector(1)
        conn2 = charger.get_connector(2)
        assert conn1.status == ConnectorStatus.CHARGING
        assert conn2.status == ConnectorStatus.CHARGING

    def test_stop_one_doesnt_affect_other(self, multi_connector_charger: ChargePoint):
        """Stopping one connector doesn't affect the other."""
        charger = multi_connector_charger

        _, resp1 = charger.start_transaction(connector_id=1)
        _, resp2 = charger.start_transaction(connector_id=2)

        charger.stop_transaction(resp1.transaction_id)

        assert charger.get_connector(1).status == ConnectorStatus.AVAILABLE
        assert charger.get_connector(2).status == ConnectorStatus.CHARGING
