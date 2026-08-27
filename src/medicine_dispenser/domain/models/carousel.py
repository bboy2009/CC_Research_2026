"""Carrier Slots, Base Positions, and carousel pose mathematics."""

from dataclasses import dataclass

from medicine_dispenser.domain.enums import BasePosition
from medicine_dispenser.domain.errors import DomainValidationError

CARRIER_SLOT_COUNT = 12
MAX_OPERATIONAL_CONTAINERS = 11
ROTATION_STEP_DEGREES = 30
HOME_POSITION = BasePosition.L


@dataclass(frozen=True, slots=True, order=True)
class CarrierSlot:
    """One indexed slot on the rotating Carrier."""

    index: int

    def __post_init__(self) -> None:
        if not 1 <= self.index <= CARRIER_SLOT_COUNT:
            raise DomainValidationError(f"Carrier Slot must be between 1 and {CARRIER_SLOT_COUNT}.")

    @property
    def code(self) -> str:
        return f"S{self.index}"

    def shifted(self, offset: int) -> "CarrierSlot":
        zero_based = (self.index - 1 + offset) % CARRIER_SLOT_COUNT
        return CarrierSlot(zero_based + 1)


@dataclass(frozen=True, slots=True)
class CarouselPose:
    """Current pose expressed by the Carrier Slot aligned with Base Position L."""

    slot_at_position_l: CarrierSlot

    @classmethod
    def home(cls) -> "CarouselPose":
        """Transient HOME reference = Carrier Slot 1 aligned with Base Position L."""
        return cls(CarrierSlot(1))

    @property
    def slot_at_position_a(self) -> CarrierSlot:
        return self.slot_at_base_position(BasePosition.A)

    def is_stable_storage_pose(self, occupied_slots: set[int]) -> bool:
        """Stable parked storage requires Base Position L to expose an empty Carrier Slot."""
        return self.slot_at_position_l.index not in occupied_slots

    @property
    def rotation_steps_from_home(self) -> int:
        return (self.slot_at_position_l.index - 1) % CARRIER_SLOT_COUNT

    def rotated_clockwise(self, steps: int = 1) -> "CarouselPose":
        return CarouselPose(self.slot_at_position_l.shifted(steps))

    def rotated_counter_clockwise(self, steps: int = 1) -> "CarouselPose":
        return CarouselPose(self.slot_at_position_l.shifted(-steps))

    def slot_at_base_position(self, base_position: BasePosition) -> CarrierSlot:
        offset_from_l = (
            base_position.position_index - BasePosition.L.position_index
        ) % CARRIER_SLOT_COUNT
        return self.slot_at_position_l.shifted(offset_from_l)

    def base_position_for_slot(self, carrier_slot: CarrierSlot) -> BasePosition:
        offset_from_l = (carrier_slot.index - self.slot_at_position_l.index) % CARRIER_SLOT_COUNT
        position_index = (BasePosition.L.position_index + offset_from_l) % CARRIER_SLOT_COUNT
        return BasePosition.from_index(position_index)

    # Historical M0-M6 compatibility views.
    @property
    def position_at_slot_l(self) -> CarrierSlot:
        return self.slot_at_position_l

    @property
    def position_at_station_a(self) -> CarrierSlot:
        return self.slot_at_position_a

    def position_at_station(self, station: BasePosition) -> CarrierSlot:
        return self.slot_at_base_position(station)

    def station_for_position(self, position: CarrierSlot) -> BasePosition:
        return self.base_position_for_slot(position)


ALL_CARRIER_SLOTS = tuple(CarrierSlot(index) for index in range(1, 13))

# Historical aliases only.
CarrierPosition = CarrierSlot
ALL_CARRIER_POSITIONS = ALL_CARRIER_SLOTS
CARRIER_POSITION_COUNT = CARRIER_SLOT_COUNT
MAX_OPERATIONAL_COMPARTMENTS = MAX_OPERATIONAL_CONTAINERS
HOME_SLOT = HOME_POSITION
