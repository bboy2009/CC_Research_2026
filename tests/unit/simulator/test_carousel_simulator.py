"""Unit tests for the stateful PrototypeDesignV4 carousel simulator."""

import pytest

from medicine_dispenser.domain.enums import Station, StationLHandoffState
from medicine_dispenser.domain.models import CarouselPose, CarrierPosition, CompartmentPlacement
from medicine_dispenser.ports import DeviceFault, DeviceOperationError, DeviceState
from medicine_dispenser.simulator import CarouselSimulator


def test_home_and_motion_follow_v4_reference() -> None:
    simulator = CarouselSimulator()
    simulator.synchronize(
        CarouselPose.home(),
        (CompartmentPlacement("C-1", CarrierPosition(7)),),
    )

    homed = simulator.home()
    assert homed.state is DeviceState.READY
    assert homed.pose.position_at_slot_l == CarrierPosition(1)
    assert homed.pose.position_at_station_a == CarrierPosition(2)

    clockwise = simulator.rotate_clockwise()
    assert clockwise.pose.position_at_slot_l == CarrierPosition(2)
    counter_clockwise = simulator.rotate_counter_clockwise()
    assert counter_clockwise.pose.position_at_slot_l == CarrierPosition(1)

    moved = simulator.move_position_to_station(CarrierPosition(7), Station.A)
    assert moved.pose.position_at_station_a == CarrierPosition(7)
    assert moved.pose.station_for_position(CarrierPosition(7)) is Station.A

    moved_to_l = simulator.move_position_to_station(CarrierPosition(7), Station.L)
    assert moved_to_l.pose.station_for_position(CarrierPosition(7)) is Station.L
    assert moved_to_l.handoff_state is StationLHandoffState.FULLY_PRESENT


def test_partial_removal_blocks_motion_until_recovery() -> None:
    simulator = CarouselSimulator()
    simulator.home()
    simulator.inject_fault(DeviceFault.PARTIAL_REMOVAL)

    assert simulator.get_status().state is DeviceState.ACCESS_WAIT
    assert simulator.get_handoff_state() is StationLHandoffState.UNSAFE_PARTIAL

    with pytest.raises(DeviceOperationError):
        simulator.rotate_clockwise()

    recovered = simulator.recover()
    assert recovered.state is DeviceState.READY
    assert recovered.active_fault is None
