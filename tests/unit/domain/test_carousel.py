"""Tests for PrototypeDesignV4 carousel pose math."""

from medicine_dispenser.domain.enums import HANDOFF_STATION, INSPECTION_STATION, Station
from medicine_dispenser.domain.models import CarouselPose, CarrierPosition


def test_v4_defines_twelve_fixed_base_slots() -> None:
    assert tuple(Station) == tuple(Station(chr(ord("A") + index)) for index in range(12))
    assert INSPECTION_STATION is Station.A
    assert HANDOFF_STATION is Station.L


def test_v4_home_is_p1_at_slot_l() -> None:
    pose = CarouselPose.home()

    assert pose.position_at_slot_l == CarrierPosition(1)
    assert pose.position_at_station(Station.L) == CarrierPosition(1)
    assert pose.position_at_station(Station.A) == CarrierPosition(2)
    assert pose.station_for_position(CarrierPosition(1)) is Station.L


def test_carousel_pose_maps_position_and_slot_without_changing_identity() -> None:
    pose = CarouselPose(CarrierPosition(7))

    assert pose.station_for_position(CarrierPosition(7)) is Station.L
    assert pose.position_at_station(Station.L) == CarrierPosition(7)
    assert pose.position_at_station(Station.A) == CarrierPosition(8)

    for position_index in range(1, 13):
        position = CarrierPosition(position_index)
        station = pose.station_for_position(position)
        assert pose.position_at_station(station) == position


def test_v4_rotation_is_thirty_degree_increment() -> None:
    pose = CarouselPose.home()
    assert pose.rotated_clockwise().position_at_slot_l == CarrierPosition(2)
    assert pose.rotated_counter_clockwise().position_at_slot_l == CarrierPosition(12)
