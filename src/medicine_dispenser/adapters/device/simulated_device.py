"""DevicePort adapter backed by the in-process V4 carousel simulator."""

from collections.abc import Sequence

from medicine_dispenser.domain.enums import Station, StationLHandoffState
from medicine_dispenser.domain.models import (
    CarouselPose,
    CarrierPosition,
    CompartmentPlacement,
)
from medicine_dispenser.ports.device_port import DeviceFault, DeviceStatus
from medicine_dispenser.simulator.carousel_simulator import CarouselSimulator


class SimulatedDeviceAdapter:
    """Production-shaped DevicePort implementation for development and tests."""

    def __init__(self, simulator: CarouselSimulator | None = None) -> None:
        self._simulator = simulator or CarouselSimulator()

    def synchronize(
        self,
        pose: CarouselPose,
        placements: Sequence[CompartmentPlacement],
    ) -> DeviceStatus:
        return self._simulator.synchronize(pose, placements)

    def home(self) -> DeviceStatus:
        return self._simulator.home()

    def get_status(self) -> DeviceStatus:
        return self._simulator.get_status()

    def move_position_to_station(
        self,
        position: CarrierPosition,
        station: Station,
    ) -> DeviceStatus:
        return self._simulator.move_position_to_station(position, station)

    def rotate_clockwise(self) -> DeviceStatus:
        return self._simulator.rotate_clockwise()

    def rotate_counter_clockwise(self) -> DeviceStatus:
        return self._simulator.rotate_counter_clockwise()

    def eject_position_at_l(self, position: CarrierPosition) -> DeviceStatus:
        return self._simulator.eject_position_at_l(position)

    def light_on(self) -> DeviceStatus:
        return self._simulator.light_on()

    def light_off(self) -> DeviceStatus:
        return self._simulator.light_off()

    def get_handoff_state(self) -> StationLHandoffState:
        return self._simulator.get_handoff_state()

    def recover(self) -> DeviceStatus:
        return self._simulator.recover()

    def inject_fault(self, fault: DeviceFault) -> DeviceStatus:
        return self._simulator.inject_fault(fault)

    def force_handoff_state(
        self,
        state: StationLHandoffState | None,
    ) -> DeviceStatus:
        return self._simulator.force_handoff_state(state)
