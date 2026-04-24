"""
Shared pytest fixtures for the EV Charger SIL test suite.

Provides pre-configured ChargePoint and FaultInjector instances
for consistent test setup across all test modules.
"""

import sys
import os

import pytest

# Ensure the project root is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from simulator.chargepoint import ChargePoint
from simulator.connector import ConnectorStatus
from simulator.fault_injector import FaultInjector


@pytest.fixture
def charger() -> ChargePoint:
    """Create a fresh ChargePoint simulator instance.

    Returns a booted charger with 1 connector, ready for testing.
    """
    cp = ChargePoint(
        charge_point_id="TEST-CP-001",
        vendor="TestVendor",
        model="TEST-MODEL",
        serial_number="TEST-SN-001",
        firmware_version="1.0.0-test",
        num_connectors=1,
        max_current_limit=32.0,
        thermal_limit=85.0,
    )
    cp.boot()
    return cp


@pytest.fixture
def unbooted_charger() -> ChargePoint:
    """Create a ChargePoint that has NOT been booted.

    Useful for testing boot sequence and pre-registration behavior.
    """
    return ChargePoint(
        charge_point_id="TEST-CP-UNBOOTED",
        firmware_version="0.9.0-test",
    )


@pytest.fixture
def multi_connector_charger() -> ChargePoint:
    """Create a ChargePoint with 2 connectors."""
    cp = ChargePoint(
        charge_point_id="TEST-CP-MULTI",
        num_connectors=2,
    )
    cp.boot()
    return cp


@pytest.fixture
def fault_injector() -> FaultInjector:
    """Create a fresh FaultInjector instance."""
    return FaultInjector()


@pytest.fixture
def charging_charger(charger: ChargePoint) -> tuple[ChargePoint, int]:
    """Create a charger with an active charging session.

    Returns:
        Tuple of (ChargePoint, transaction_id)
    """
    _, resp = charger.start_transaction(connector_id=1, id_tag="TEST-RFID")
    return charger, resp.transaction_id
