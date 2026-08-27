"""Pure in-process Mechanical Design V4 carousel simulator."""

from collections.abc import Sequence
from threading import RLock

from medicine_dispenser.domain.enums import BasePosition, PositionLHandoffState
from medicine_dispenser.domain.models import CarouselPose, CarrierSlot, ContainerPlacement
from medicine_dispenser.ports.device_port import (
    DeviceFault,
    DeviceOperationError,
    DeviceState,
    DeviceStatus,
)


class CarouselSimulator:
    """Stateful V4 simulator used behind the production DevicePort contract."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._pose = CarouselPose.home()
        self._placements: tuple[ContainerPlacement, ...] = ()
        self._state = DeviceState.POWER_ON
        self._homed = False
        self._lights_on = False
        self._active_fault: DeviceFault | None = None
        self._handoff_override: PositionLHandoffState | None = None
        self._last_action = "Simulator powered on"

    def _derived_handoff_state(self) -> PositionLHandoffState:
        if self._handoff_override is not None:
            return self._handoff_override

        position_at_l = self._pose.slot_at_base_position(BasePosition.L)
        occupied = any(placement.carrier_slot == position_at_l for placement in self._placements)
        return PositionLHandoffState.FULLY_PRESENT if occupied else PositionLHandoffState.EMPTY

    def _safe_idle_state(self) -> DeviceState:
        handoff = self._derived_handoff_state()
        if handoff in {PositionLHandoffState.UNSAFE_PARTIAL, PositionLHandoffState.UNKNOWN}:
            return DeviceState.ACCESS_WAIT
        return DeviceState.READY if self._homed else DeviceState.POWER_ON

    def _status(self) -> DeviceStatus:
        return DeviceStatus(
            state=self._state,
            pose=self._pose,
            handoff_state=self._derived_handoff_state(),
            lights_on=self._lights_on,
            active_fault=self._active_fault,
            homed=self._homed,
            last_action=self._last_action,
        )

    def synchronize(
        self,
        pose: CarouselPose,
        placements: Sequence[ContainerPlacement],
    ) -> DeviceStatus:
        with self._lock:
            self._pose = pose
            self._placements = tuple(placements)
            if self._state is not DeviceState.FAULT:
                self._state = self._safe_idle_state()
            self._last_action = "Simulator synchronized with persisted carousel state"
            return self._status()

    def get_status(self) -> DeviceStatus:
        with self._lock:
            return self._status()

    def home(self) -> DeviceStatus:
        """Establish Transient HOME reference: Carrier Slot 1 aligned with Base Position L."""

        with self._lock:
            self._state = DeviceState.HOMING
            self._last_action = "Homing"
            if self._active_fault is DeviceFault.HOMING_FAILURE:
                self._state = DeviceState.FAULT
                self._homed = False
                self._last_action = "Homing failed"
                raise DeviceOperationError("Simulated homing failure.")

            self._pose = CarouselPose.home()
            self._homed = True
            self._state = self._safe_idle_state()
            self._last_action = "HOME reference established: Slot 1 @ Position L"
            return self._status()

    def _check_motion_allowed(self) -> None:
        if not self._homed:
            raise DeviceOperationError("Device must be homed before movement.")
        if self._state is DeviceState.FAULT:
            raise DeviceOperationError("Device is in FAULT; recover before movement.")
        handoff = self._derived_handoff_state()
        if handoff is PositionLHandoffState.UNSAFE_PARTIAL:
            self._state = DeviceState.ACCESS_WAIT
            self._last_action = "Movement blocked by partial state at Base Position L"
            raise DeviceOperationError(
                "Movement inhibited while Base Position L is partially occupied."
            )
        if handoff is PositionLHandoffState.UNKNOWN:
            self._state = DeviceState.ACCESS_WAIT
            self._last_action = "Movement blocked by unknown Base Position L state"
            raise DeviceOperationError("Movement inhibited while Base Position L state is unknown.")
        if self._active_fault is DeviceFault.MOTION_TIMEOUT:
            self._state = DeviceState.FAULT
            self._last_action = "Movement timed out"
            raise DeviceOperationError("Simulated motion timeout.")
        if self._active_fault is DeviceFault.MOTOR_FAILURE:
            self._state = DeviceState.FAULT
            self._last_action = "Motor failure during movement"
            raise DeviceOperationError("Simulated motor failure.")

    def move_carrier_slot_to_base_position(
        self,
        carrier_slot: CarrierSlot,
        base_position: BasePosition,
    ) -> DeviceStatus:
        with self._lock:
            self._check_motion_allowed()
            if self._active_fault is DeviceFault.MISSING_COMPARTMENT:
                self._state = DeviceState.FAULT
                self._last_action = "Expected container missing"
                raise DeviceOperationError("Simulated missing-container fault.")

            self._state = DeviceState.MOVING
            # Compute the position that must be at L when ``carrier_slot`` is at ``base_position``.
            offset_from_l = (base_position.position_index - BasePosition.L.position_index) % 12
            slot_at_l = carrier_slot.shifted(-offset_from_l)
            self._pose = CarouselPose(slot_at_l)
            self._state = self._safe_idle_state()
            self._last_action = f"Moved {carrier_slot.code} to Base Position {base_position.value}"
            return self._status()

    def move_position_to_station(
        self, position: CarrierSlot, station: BasePosition
    ) -> DeviceStatus:
        """Historical M0-M6 compatibility alias."""
        return self.move_carrier_slot_to_base_position(position, station)

    def rotate_clockwise(self) -> DeviceStatus:
        """Rotate exactly one V4 mechanical increment: 30 degrees clockwise."""

        with self._lock:
            self._check_motion_allowed()
            self._state = DeviceState.MOVING
            self._pose = self._pose.rotated_clockwise()
            self._state = self._safe_idle_state()
            self._last_action = "Rotated clockwise 30 degrees"
            return self._status()

    def rotate_counter_clockwise(self) -> DeviceStatus:
        """Rotate exactly one V4 mechanical increment: 30 degrees counter-clockwise."""

        with self._lock:
            self._check_motion_allowed()
            self._state = DeviceState.MOVING
            self._pose = self._pose.rotated_counter_clockwise()
            self._state = self._safe_idle_state()
            self._last_action = "Rotated counter-clockwise 30 degrees"
            return self._status()

    def eject_carrier_slot_at_position_l(self, position: CarrierSlot) -> DeviceStatus:
        """Simulate ejecting the container aligned with fixed Base Position L."""

        with self._lock:
            self._check_motion_allowed()
            if self._pose.slot_at_base_position(BasePosition.L) != position:
                raise DeviceOperationError(
                    f"{position.code} must be aligned with Base Position L to eject."
                )
            if not any(p.carrier_slot == position for p in self._placements):
                raise DeviceOperationError(
                    f"{position.code} is empty; no container can be ejected."
                )
            if self._active_fault is DeviceFault.EJECT_FAILURE:
                self._state = DeviceState.FAULT
                self._last_action = "Container ejection failed"
                raise DeviceOperationError("Simulated container ejection failure.")

            self._state = DeviceState.EJECTING
            # The external handoff/pickup area now contains the ejected container. The
            # persisted placement is removed by the application workflow after this succeeds.
            self._handoff_override = PositionLHandoffState.FULLY_PRESENT
            self._state = DeviceState.READY
            self._last_action = f"Ejected container from {position.code} at Base Position L"
            return self._status()

    def light_on(self) -> DeviceStatus:
        with self._lock:
            self._lights_on = True
            self._last_action = "Inspection lighting enabled"
            return self._status()

    def light_off(self) -> DeviceStatus:
        with self._lock:
            self._lights_on = False
            self._last_action = "Inspection lighting disabled"
            return self._status()

    def get_position_l_handoff_state(self) -> PositionLHandoffState:
        with self._lock:
            return self._derived_handoff_state()

    def get_handoff_state(self) -> PositionLHandoffState:
        """Historical M0-M6 compatibility alias."""
        return self.get_position_l_handoff_state()

    def inject_fault(self, fault: DeviceFault) -> DeviceStatus:
        with self._lock:
            self._active_fault = fault
            if fault is DeviceFault.PARTIAL_REMOVAL:
                self._handoff_override = PositionLHandoffState.UNSAFE_PARTIAL
                self._state = DeviceState.ACCESS_WAIT
            elif fault is DeviceFault.UNKNOWN_HANDOFF:
                self._handoff_override = PositionLHandoffState.UNKNOWN
                self._state = DeviceState.ACCESS_WAIT
            self._last_action = f"Injected simulator fault: {fault.value}"
            return self._status()

    def force_handoff_state(self, state: PositionLHandoffState | None) -> DeviceStatus:
        with self._lock:
            self._handoff_override = state
            if state is None:
                if self._active_fault in {DeviceFault.PARTIAL_REMOVAL, DeviceFault.UNKNOWN_HANDOFF}:
                    self._active_fault = None
                self._last_action = "Base Position L state returned to automatic simulation"
            else:
                self._last_action = f"Base Position L state forced to {state.value}"
            if self._state is not DeviceState.FAULT:
                self._state = self._safe_idle_state()
            return self._status()

    def recover(self) -> DeviceStatus:
        with self._lock:
            self._active_fault = None
            self._handoff_override = None
            self._state = self._safe_idle_state()
            self._last_action = "Simulator recovered; injected faults cleared"
            return self._status()
