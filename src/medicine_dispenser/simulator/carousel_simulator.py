"""Pure in-process Mechanical Design V4 carousel simulator."""

from collections.abc import Sequence
from threading import RLock

from medicine_dispenser.domain.enums import Station, StationLHandoffState
from medicine_dispenser.domain.models import CarouselPose, CarrierPosition, CompartmentPlacement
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
        self._placements: tuple[CompartmentPlacement, ...] = ()
        self._state = DeviceState.POWER_ON
        self._homed = False
        self._lights_on = False
        self._active_fault: DeviceFault | None = None
        self._handoff_override: StationLHandoffState | None = None
        self._last_action = "Simulator powered on"

    def _derived_handoff_state(self) -> StationLHandoffState:
        if self._handoff_override is not None:
            return self._handoff_override

        position_at_l = self._pose.position_at_station(Station.L)
        occupied = any(
            placement.carrier_position == position_at_l for placement in self._placements
        )
        return StationLHandoffState.FULLY_PRESENT if occupied else StationLHandoffState.EMPTY

    def _safe_idle_state(self) -> DeviceState:
        handoff = self._derived_handoff_state()
        if handoff in {StationLHandoffState.UNSAFE_PARTIAL, StationLHandoffState.UNKNOWN}:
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
        placements: Sequence[CompartmentPlacement],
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
        """Establish PrototypeDesignV4 HOME: P1 aligned with fixed Slot L."""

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
            self._last_action = "Home/reference established at P01 -> Slot L"
            return self._status()

    def _check_motion_allowed(self) -> None:
        if not self._homed:
            raise DeviceOperationError("Device must be homed before movement.")
        if self._state is DeviceState.FAULT:
            raise DeviceOperationError("Device is in FAULT; recover before movement.")
        handoff = self._derived_handoff_state()
        if handoff is StationLHandoffState.UNSAFE_PARTIAL:
            self._state = DeviceState.ACCESS_WAIT
            self._last_action = "Movement blocked by partial state at Slot L"
            raise DeviceOperationError("Movement inhibited while Slot L is partially occupied.")
        if handoff is StationLHandoffState.UNKNOWN:
            self._state = DeviceState.ACCESS_WAIT
            self._last_action = "Movement blocked by unknown Slot-L state"
            raise DeviceOperationError("Movement inhibited while Slot-L state is unknown.")
        if self._active_fault is DeviceFault.MOTION_TIMEOUT:
            self._state = DeviceState.FAULT
            self._last_action = "Movement timed out"
            raise DeviceOperationError("Simulated motion timeout.")
        if self._active_fault is DeviceFault.MOTOR_FAILURE:
            self._state = DeviceState.FAULT
            self._last_action = "Motor failure during movement"
            raise DeviceOperationError("Simulated motor failure.")

    def move_position_to_station(
        self,
        position: CarrierPosition,
        station: Station,
    ) -> DeviceStatus:
        with self._lock:
            self._check_motion_allowed()
            if self._active_fault is DeviceFault.MISSING_COMPARTMENT:
                self._state = DeviceState.FAULT
                self._last_action = "Expected compartment missing"
                raise DeviceOperationError("Simulated missing-compartment fault.")

            self._state = DeviceState.MOVING
            # Compute the position that must be at L when ``position`` is at ``station``.
            offset_from_l = (station.station_index - Station.L.station_index) % 12
            position_at_l = position.shifted(-offset_from_l)
            self._pose = CarouselPose(position_at_l)
            self._state = self._safe_idle_state()
            self._last_action = f"Moved {position.code} to fixed Slot {station.value}"
            return self._status()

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

    def eject_position_at_l(self, position: CarrierPosition) -> DeviceStatus:
        """Simulate ejecting the compartment aligned with fixed Slot L."""

        with self._lock:
            self._check_motion_allowed()
            if self._pose.position_at_station(Station.L) != position:
                raise DeviceOperationError(f"{position.code} must be aligned with Slot L to eject.")
            if not any(p.carrier_position == position for p in self._placements):
                raise DeviceOperationError(
                    f"{position.code} is empty; no compartment can be ejected."
                )
            if self._active_fault is DeviceFault.EJECT_FAILURE:
                self._state = DeviceState.FAULT
                self._last_action = "Compartment ejection failed"
                raise DeviceOperationError("Simulated compartment ejection failure.")

            self._state = DeviceState.EJECTING
            # The external handoff/pickup area now contains the ejected compartment. The
            # persisted placement is removed by the application workflow after this succeeds.
            self._handoff_override = StationLHandoffState.FULLY_PRESENT
            self._state = DeviceState.READY
            self._last_action = f"Ejected compartment from {position.code} at Slot L"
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

    def get_handoff_state(self) -> StationLHandoffState:
        with self._lock:
            return self._derived_handoff_state()

    def inject_fault(self, fault: DeviceFault) -> DeviceStatus:
        with self._lock:
            self._active_fault = fault
            if fault is DeviceFault.PARTIAL_REMOVAL:
                self._handoff_override = StationLHandoffState.UNSAFE_PARTIAL
                self._state = DeviceState.ACCESS_WAIT
            elif fault is DeviceFault.UNKNOWN_HANDOFF:
                self._handoff_override = StationLHandoffState.UNKNOWN
                self._state = DeviceState.ACCESS_WAIT
            self._last_action = f"Injected simulator fault: {fault.value}"
            return self._status()

    def force_handoff_state(self, state: StationLHandoffState | None) -> DeviceStatus:
        with self._lock:
            self._handoff_override = state
            if state is None:
                if self._active_fault in {DeviceFault.PARTIAL_REMOVAL, DeviceFault.UNKNOWN_HANDOFF}:
                    self._active_fault = None
                self._last_action = "Slot-L state returned to automatic simulation"
            else:
                self._last_action = f"Slot-L state forced to {state.value}"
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
