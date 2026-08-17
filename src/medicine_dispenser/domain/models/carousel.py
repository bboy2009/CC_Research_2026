"""Mechanical Design V3 carrier positions, fixed stations, and pose math."""

from dataclasses import dataclass

from medicine_dispenser.domain.enums import Station
from medicine_dispenser.domain.errors import DomainValidationError

CARRIER_POSITION_COUNT = 12
MAX_OPERATIONAL_COMPARTMENTS = 11


@dataclass(frozen=True, slots=True, order=True)
class CarrierPosition:
    """One indexed position on the rotating carrier."""

    index: int

    def __post_init__(self) -> None:
        if not 1 <= self.index <= CARRIER_POSITION_COUNT:
            raise DomainValidationError(
                f"Carrier position must be between 1 and {CARRIER_POSITION_COUNT}."
            )

    @property
    def code(self) -> str:
        """Return the stable application-facing position code."""

        return f"P{self.index:02d}"

    def shifted(self, offset: int) -> "CarrierPosition":
        """Return a position shifted cyclically by the supplied logical offset."""

        zero_based = (self.index - 1 + offset) % CARRIER_POSITION_COUNT
        return CarrierPosition(zero_based + 1)


@dataclass(frozen=True, slots=True)
class CarouselPose:
    """Current rotational pose expressed by the carrier position aligned to Station A.

    Stations are fixed on the base. Carrier positions rotate underneath them. The logical
    direction used here is A -> B -> ... -> L and P01 -> P02 -> ... -> P12. A later physical
    DevicePort adapter may translate this logical convention to motor direction/steps.
    """

    position_at_station_a: CarrierPosition

    def position_at_station(self, station: Station) -> CarrierPosition:
        """Return which carrier position is currently aligned to a fixed station."""

        return self.position_at_station_a.shifted(station.station_index)

    def station_for_position(self, position: CarrierPosition) -> Station:
        """Return the fixed station currently aligned to a carrier position."""

        offset = (position.index - self.position_at_station_a.index) % CARRIER_POSITION_COUNT
        return Station.from_index(offset)


ALL_CARRIER_POSITIONS = tuple(CarrierPosition(index) for index in range(1, 13))
