"""
OCPP 1.6 message types for the SIL simulator.

Implements the core OCPP 1.6 message format using Call, CallResult, and CallError
message types. Each message class represents a real OCPP 1.6 operation used in
EV charging station communication.

Reference: Open Charge Point Protocol 1.6 Specification
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class OCPPMessageType(Enum):
    """OCPP 1.6 message types (Section 4.1)."""

    CALL = 2  # Client-to-server request
    CALL_RESULT = 3  # Server-to-client response
    CALL_ERROR = 4  # Server-to-client error response


class OCPPAction(Enum):
    """OCPP 1.6 action names (operations)."""

    BOOT_NOTIFICATION = "BootNotification"
    STATUS_NOTIFICATION = "StatusNotification"
    START_TRANSACTION = "StartTransaction"
    STOP_TRANSACTION = "StopTransaction"
    METER_VALUES = "MeterValues"
    HEARTBEAT = "Heartbeat"
    REMOTE_START_TRANSACTION = "RemoteStartTransaction"
    REMOTE_STOP_TRANSACTION = "RemoteStopTransaction"
    RESET = "Reset"


class RegistrationStatus(Enum):
    """OCPP 1.6 BootNotification registration status."""

    ACCEPTED = "Accepted"
    PENDING = "Pending"
    REJECTED = "Rejected"


class ResetType(Enum):
    """OCPP 1.6 reset types."""

    HARD = "Hard"
    SOFT = "Soft"


class RemoteStartStopStatus(Enum):
    """OCPP 1.6 remote start/stop response status."""

    ACCEPTED = "Accepted"
    REJECTED = "Rejected"


@dataclass
class OCPPMessage:
    """Base OCPP 1.6 message format.

    OCPP messages are JSON arrays with the format:
    [MessageTypeId, UniqueId, Action/Payload, ...]
    """

    message_type: OCPPMessageType = OCPPMessageType.CALL
    unique_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        """Serialize message to dictionary representation."""
        return {
            "message_type": self.message_type.value,
            "unique_id": self.unique_id,
            "timestamp": self.timestamp.isoformat(),
        }


# ---------------------------------------------------------------------------
# BootNotification (Section 5.2)
# Sent by the Charge Point to the Central System after startup.
# ---------------------------------------------------------------------------


@dataclass
class BootNotificationRequest(OCPPMessage):
    """Charge Point → Central System: Announce charger identity on boot."""

    charge_point_vendor: str = "SIL_Simulator"
    charge_point_model: str = "EVSE-SIM-001"
    charge_point_serial_number: str = "SN-00001"
    firmware_version: str = "1.0.0"

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.BOOT_NOTIFICATION.value,
                "charge_point_vendor": self.charge_point_vendor,
                "charge_point_model": self.charge_point_model,
                "charge_point_serial_number": self.charge_point_serial_number,
                "firmware_version": self.firmware_version,
            }
        )
        return base


@dataclass
class BootNotificationResponse(OCPPMessage):
    """Central System → Charge Point: Accept or reject the boot notification."""

    status: RegistrationStatus = RegistrationStatus.ACCEPTED
    current_time: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    interval: int = 300  # Heartbeat interval in seconds

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL_RESULT

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.BOOT_NOTIFICATION.value,
                "status": self.status.value,
                "current_time": self.current_time.isoformat(),
                "interval": self.interval,
            }
        )
        return base


# ---------------------------------------------------------------------------
# StatusNotification (Section 5.15)
# Sent by the Charge Point to inform the Central System about connector status.
# ---------------------------------------------------------------------------


@dataclass
class StatusNotificationRequest(OCPPMessage):
    """Charge Point → Central System: Report connector status change."""

    connector_id: int = 1
    status: str = "Available"  # ConnectorStatus value
    error_code: str = "NoError"
    info: str = ""
    vendor_error_code: str = ""

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.STATUS_NOTIFICATION.value,
                "connector_id": self.connector_id,
                "status": self.status,
                "error_code": self.error_code,
                "info": self.info,
            }
        )
        return base


# ---------------------------------------------------------------------------
# StartTransaction / StopTransaction (Section 5.14 / 5.16)
# ---------------------------------------------------------------------------


@dataclass
class StartTransactionRequest(OCPPMessage):
    """Charge Point → Central System: Request to start a charging transaction."""

    connector_id: int = 1
    id_tag: str = "RFID-001"
    meter_start: int = 0  # Wh
    reservation_id: int | None = None

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.START_TRANSACTION.value,
                "connector_id": self.connector_id,
                "id_tag": self.id_tag,
                "meter_start": self.meter_start,
                "timestamp": self.timestamp.isoformat(),
            }
        )
        return base


@dataclass
class StartTransactionResponse(OCPPMessage):
    """Central System → Charge Point: Confirm transaction started."""

    transaction_id: int = 0
    id_tag_info_status: str = "Accepted"

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL_RESULT

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.START_TRANSACTION.value,
                "transaction_id": self.transaction_id,
                "id_tag_info": {"status": self.id_tag_info_status},
            }
        )
        return base


@dataclass
class StopTransactionRequest(OCPPMessage):
    """Charge Point → Central System: Request to stop a charging transaction."""

    transaction_id: int = 0
    meter_stop: int = 0  # Wh
    reason: str = "Local"  # Local, Remote, EmergencyStop, EVDisconnected, etc.
    id_tag: str = "RFID-001"

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.STOP_TRANSACTION.value,
                "transaction_id": self.transaction_id,
                "meter_stop": self.meter_stop,
                "reason": self.reason,
                "timestamp": self.timestamp.isoformat(),
            }
        )
        return base


@dataclass
class StopTransactionResponse(OCPPMessage):
    """Central System → Charge Point: Confirm transaction stopped."""

    id_tag_info_status: str = "Accepted"

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL_RESULT

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.STOP_TRANSACTION.value,
                "id_tag_info": {"status": self.id_tag_info_status},
            }
        )
        return base


# ---------------------------------------------------------------------------
# MeterValues (Section 5.9)
# Periodic energy/power readings during a charging session.
# ---------------------------------------------------------------------------


@dataclass
class MeterValuesRequest(OCPPMessage):
    """Charge Point → Central System: Report meter readings."""

    connector_id: int = 1
    transaction_id: int | None = None
    meter_values: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.METER_VALUES.value,
                "connector_id": self.connector_id,
                "transaction_id": self.transaction_id,
                "meter_value": self.meter_values,
            }
        )
        return base


# ---------------------------------------------------------------------------
# Heartbeat (Section 5.6)
# ---------------------------------------------------------------------------


@dataclass
class HeartbeatRequest(OCPPMessage):
    """Charge Point → Central System: Keepalive ping."""

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base["action"] = OCPPAction.HEARTBEAT.value
        return base


@dataclass
class HeartbeatResponse(OCPPMessage):
    """Central System → Charge Point: Heartbeat acknowledgment with server time."""

    current_time: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL_RESULT

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.HEARTBEAT.value,
                "current_time": self.current_time.isoformat(),
            }
        )
        return base


# ---------------------------------------------------------------------------
# RemoteStartTransaction / RemoteStopTransaction (Section 5.10 / 5.11)
# Initiated by the Central System to remotely control charging.
# ---------------------------------------------------------------------------


@dataclass
class RemoteStartTransactionRequest(OCPPMessage):
    """Central System → Charge Point: Remotely start a transaction."""

    connector_id: int = 1
    id_tag: str = "REMOTE-001"

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.REMOTE_START_TRANSACTION.value,
                "connector_id": self.connector_id,
                "id_tag": self.id_tag,
            }
        )
        return base


@dataclass
class RemoteStopTransactionRequest(OCPPMessage):
    """Central System → Charge Point: Remotely stop a transaction."""

    transaction_id: int = 0

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.REMOTE_STOP_TRANSACTION.value,
                "transaction_id": self.transaction_id,
            }
        )
        return base


# ---------------------------------------------------------------------------
# Reset (Section 5.12)
# ---------------------------------------------------------------------------


@dataclass
class ResetRequest(OCPPMessage):
    """Central System → Charge Point: Reset the charging station."""

    reset_type: ResetType = ResetType.SOFT

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.RESET.value,
                "type": self.reset_type.value,
            }
        )
        return base


@dataclass
class ResetResponse(OCPPMessage):
    """Charge Point → Central System: Acknowledge reset command."""

    status: str = "Accepted"

    def __post_init__(self):
        self.message_type = OCPPMessageType.CALL_RESULT

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        base.update(
            {
                "action": OCPPAction.RESET.value,
                "status": self.status,
            }
        )
        return base
