"""Tests for Mechanical Design V3 carousel pose math."""

from medicine_dispenser.domain.enums import HANDOFF_STATION, INSPECTION_STATION, Station
from medicine_dispenser.domain.models import CarouselPose, CarrierPosition


def test_v3_defines_twelve_fixed_stations() -> None:
    assert tuple(Station) == tuple(Station(chr(ord("A") + index)) for index in range(12))
    assert INSPECTION_STATION is Station.A
    assert HANDOFF_STATION is Station.L


def test_carousel_pose_maps_position_and_station_without_changing_identity() -> None:
    pose = CarouselPose(position_at_station_a=CarrierPosition(7))

    assert pose.station_for_position(CarrierPosition(7)) is Station.A
    assert pose.position_at_station(Station.A) == CarrierPosition(7)
    assert pose.position_at_station(Station.L) == CarrierPosition(6)

    for position_index in range(1, 13):
        position = CarrierPosition(position_index)
        station = pose.station_for_position(position)
        assert pose.position_at_station(station) == position
