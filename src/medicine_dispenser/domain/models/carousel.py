"""Mechanical Design V4 carrier positions, fixed base slots, and pose math."""

from dataclasses import dataclass

from medicine_dispenser.domain.enums import Station
from medicine_dispenser.domain.errors import DomainValidationError

CARRIER_POSITION_COUNT = 12
MAX_OPERATIONAL_COMPARTMENTS = 11
ROTATION_STEP_DEGREES = 30
HOME_SLOT = Station.L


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
        """Return a position shifted cyclically by logical 30-degree steps."""

        zero_based = (self.index - 1 + offset) % CARRIER_POSITION_COUNT
        return CarrierPosition(zero_based + 1)


@dataclass(frozen=True, slots=True)
class CarouselPose:
    """Current V4 pose expressed by the carrier position aligned with base Slot L.

    PrototypeDesignV4 defines HOME as P1 aligned to base Slot L. Each logical
    clockwise/counter-clockwise actuation changes the pose by one 30-degree step.

    ``position_at_station_a`` remains as a compatibility property for M0-M4 code and
    persisted schema created before V4. New code should prefer ``position_at_slot_l``.
    """

    position_at_slot_l: CarrierPosition

    @classmethod
    def home(cls) -> "CarouselPose":
        """Return the canonical V4 home pose: P1 at Slot L."""

        return cls(CarrierPosition(1))

    @property
    def position_at_station_a(self) -> CarrierPosition:
        """Compatibility view of the position aligned to fixed Slot/Station A."""

        return self.position_at_station(Station.A)

    @property
    def rotation_steps_from_home(self) -> int:
        """Return clockwise 30-degree steps from V4 home."""

        return (self.position_at_slot_l.index - 1) % CARRIER_POSITION_COUNT

    def rotated_clockwise(self, steps: int = 1) -> "CarouselPose":
        """Return the pose after clockwise rotation by ``steps`` 30-degree increments."""

        return CarouselPose(self.position_at_slot_l.shifted(steps))

    def rotated_counter_clockwise(self, steps: int = 1) -> "CarouselPose":
        """Return the pose after counter-clockwise rotation by ``steps`` increments."""

        return CarouselPose(self.position_at_slot_l.shifted(-steps))

    def position_at_station(self, station: Station) -> CarrierPosition:
        """Return which carrier position is aligned to a fixed base slot."""

        # L is index 11. At HOME P1 is at L, P2 is at A, P3 at B, ... P12 at K.
        offset_from_l = (station.station_index - Station.L.station_index) % CARRIER_POSITION_COUNT
        return self.position_at_slot_l.shifted(offset_from_l)

    def station_for_position(self, position: CarrierPosition) -> Station:
        """Return the fixed base slot currently aligned to a carrier position."""

        offset_from_l = (position.index - self.position_at_slot_l.index) % CARRIER_POSITION_COUNT
        station_index = (Station.L.station_index + offset_from_l) % CARRIER_POSITION_COUNT
        return Station.from_index(station_index)


ALL_CARRIER_POSITIONS = tuple(CarrierPosition(index) for index in range(1, 13))
