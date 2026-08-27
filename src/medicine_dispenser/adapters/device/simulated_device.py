"""DevicePort adapter backed by the in-process V4 carousel simulator."""

from collections.abc import Sequence

from medicine_dispenser.domain.enums import BasePosition, PositionLHandoffState
from medicine_dispenser.domain.models import (
    CarouselPose,
    CarrierSlot,
    ContainerPlacement,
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
        placements: Sequence[ContainerPlacement],
    ) -> DeviceStatus:
        return self._simulator.synchronize(pose, placements)

    def home(self) -> DeviceStatus:
        return self._simulator.home()

    def get_status(self) -> DeviceStatus:
        return self._simulator.get_status()

    def move_carrier_slot_to_base_position(
        self,
        carrier_slot: CarrierSlot,
        base_position: BasePosition,
    ) -> DeviceStatus:
        return self._simulator.move_carrier_slot_to_base_position(
            carrier_slot,
            base_position,
        )

    def rotate_clockwise(self) -> DeviceStatus:
        return self._simulator.rotate_clockwise()

    def rotate_counter_clockwise(self) -> DeviceStatus:
        return self._simulator.rotate_counter_clockwise()

    def eject_carrier_slot_at_position_l(
        self,
        carrier_slot: CarrierSlot,
    ) -> DeviceStatus:
        return self._simulator.eject_carrier_slot_at_position_l(carrier_slot)

    def light_on(self) -> DeviceStatus:
        return self._simulator.light_on()

    def light_off(self) -> DeviceStatus:
        return self._simulator.light_off()

    def get_position_l_handoff_state(self) -> PositionLHandoffState:
        return self._simulator.get_position_l_handoff_state()

    def recover(self) -> DeviceStatus:
        return self._simulator.recover()

    def inject_fault(self, fault: DeviceFault) -> DeviceStatus:
        return self._simulator.inject_fault(fault)

    def force_handoff_state(
        self,
        state: PositionLHandoffState | None,
    ) -> DeviceStatus:
        return self._simulator.force_handoff_state(state)
