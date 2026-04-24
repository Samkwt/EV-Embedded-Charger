"""
EV Charging Station Software-in-the-Loop (SIL) Simulator

Simulates an OCPP 1.6-compliant EV charging station for automated testing.
Provides a realistic state machine, meter value generation, fault injection,
and OCPP message handling without requiring physical hardware.
"""

from .chargepoint import ChargePoint
from .connector import Connector, ConnectorStatus
from .meter_values import MeterValues
from .ocpp_messages import (
    OCPPMessage,
    OCPPMessageType,
    BootNotificationRequest,
    BootNotificationResponse,
    StatusNotificationRequest,
    StartTransactionRequest,
    StartTransactionResponse,
    StopTransactionRequest,
    StopTransactionResponse,
    MeterValuesRequest,
    HeartbeatRequest,
    HeartbeatResponse,
    RemoteStartTransactionRequest,
    RemoteStopTransactionRequest,
    ResetRequest,
    ResetResponse,
)
from .fault_injector import FaultInjector, FaultType

__all__ = [
    "ChargePoint",
    "Connector",
    "ConnectorStatus",
    "MeterValues",
    "OCPPMessage",
    "OCPPMessageType",
    "BootNotificationRequest",
    "BootNotificationResponse",
    "StatusNotificationRequest",
    "StartTransactionRequest",
    "StartTransactionResponse",
    "StopTransactionRequest",
    "StopTransactionResponse",
    "MeterValuesRequest",
    "HeartbeatRequest",
    "HeartbeatResponse",
    "RemoteStartTransactionRequest",
    "RemoteStopTransactionRequest",
    "ResetRequest",
    "ResetResponse",
    "FaultInjector",
    "FaultType",
]
