"""Tests for PrototypeDesignV4 carousel pose math."""

from medicine_dispenser.domain.enums import HANDOFF_STATION, INSPECTION_STATION, BasePosition
from medicine_dispenser.domain.models import CarouselPose, CarrierSlot


def test_v4_defines_twelve_fixed_base_slots() -> None:
    assert tuple(BasePosition) == tuple(BasePosition(chr(ord("A") + index)) for index in range(12))
    assert INSPECTION_STATION is BasePosition.A
    assert HANDOFF_STATION is BasePosition.L


def test_v4_home_is_p1_at_slot_l() -> None:
    pose = CarouselPose.home()

    assert pose.slot_at_position_l == CarrierSlot(1)
    assert pose.position_at_station(BasePosition.L) == CarrierSlot(1)
    assert pose.position_at_station(BasePosition.A) == CarrierSlot(2)
    assert pose.station_for_position(CarrierSlot(1)) is BasePosition.L


def test_carousel_pose_maps_position_and_slot_without_changing_identity() -> None:
    pose = CarouselPose(CarrierSlot(7))

    assert pose.station_for_position(CarrierSlot(7)) is BasePosition.L
    assert pose.position_at_station(BasePosition.L) == CarrierSlot(7)
    assert pose.position_at_station(BasePosition.A) == CarrierSlot(8)

    for position_index in range(1, 13):
        position = CarrierSlot(position_index)
        station = pose.station_for_position(position)
        assert pose.position_at_station(station) == position


def test_v4_rotation_is_thirty_degree_increment() -> None:
    pose = CarouselPose.home()
    assert pose.rotated_clockwise().slot_at_position_l == CarrierSlot(2)
    assert pose.rotated_counter_clockwise().slot_at_position_l == CarrierSlot(12)
