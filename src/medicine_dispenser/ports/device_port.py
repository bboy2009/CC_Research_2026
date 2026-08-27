"""Application-facing device and simulation-control ports."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from medicine_dispenser.domain.enums import BasePosition, PositionLHandoffState
from medicine_dispenser.domain.models import (
    CarouselPose,
    CarrierSlot,
    ContainerPlacement,
)


class DeviceState(StrEnum):
    """High-level physical device state visible to the application."""

    POWER_ON = "POWER_ON"
    HOMING = "HOMING"
    READY = "READY"
    MOVING = "MOVING"
    ACCESS_WAIT = "ACCESS_WAIT"
    EJECTING = "EJECTING"
    FAULT = "FAULT"


class PhysicalTrustState(StrEnum):
    TRUSTED = "TRUSTED"
    UNTRUSTED = "UNTRUSTED"


class DeviceFault(StrEnum):
    """Faults supported by the stateful simulator."""

    HOMING_FAILURE = "HOMING_FAILURE"
    MOTION_TIMEOUT = "MOTION_TIMEOUT"
    PARTIAL_REMOVAL = "PARTIAL_REMOVAL"
    UNKNOWN_HANDOFF = "UNKNOWN_HANDOFF"
    MISSING_COMPARTMENT = "MISSING_COMPARTMENT"
    MOTOR_FAILURE = "MOTOR_FAILURE"
    EJECT_FAILURE = "EJECT_FAILURE"


class DeviceOperationError(RuntimeError):
    """Raised when a device operation cannot safely complete."""


@dataclass(frozen=True, slots=True)
class DeviceStatus:
    """Current application-facing status of the device."""

    state: DeviceState
    pose: CarouselPose
    handoff_state: PositionLHandoffState
    lights_on: bool
    active_fault: DeviceFault | None
    homed: bool
    last_action: str
    physical_trust: PhysicalTrustState = PhysicalTrustState.TRUSTED


class DevicePort(Protocol):
    """Stable application-facing mechanical device interface."""

    def home(self) -> DeviceStatus: ...

    def get_status(self) -> DeviceStatus: ...

    def move_carrier_slot_to_base_position(
        self,
        carrier_slot: CarrierSlot,
        base_position: BasePosition,
    ) -> DeviceStatus: ...

    def rotate_clockwise(self) -> DeviceStatus: ...

    def rotate_counter_clockwise(self) -> DeviceStatus: ...

    def eject_carrier_slot_at_position_l(self, carrier_slot: CarrierSlot) -> DeviceStatus: ...

    def light_on(self) -> DeviceStatus: ...

    def light_off(self) -> DeviceStatus: ...

    def get_position_l_handoff_state(self) -> PositionLHandoffState: ...

    def recover(self) -> DeviceStatus: ...


class SimulationControlPort(Protocol):
    """Development-only controls intentionally excluded from normal product UI."""

    def synchronize(
        self,
        pose: CarouselPose,
        placements: Sequence[ContainerPlacement],
    ) -> DeviceStatus: ...

    def inject_fault(self, fault: DeviceFault) -> DeviceStatus: ...

    def force_handoff_state(
        self,
        state: PositionLHandoffState | None,
    ) -> DeviceStatus: ...
