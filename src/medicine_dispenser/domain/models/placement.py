"""Dynamic mapping between compartment identity and rotating carrier positions."""

from collections.abc import Iterable
from dataclasses import dataclass

from medicine_dispenser.domain.errors import PlacementInvariantError
from medicine_dispenser.domain.models.carousel import (
    MAX_OPERATIONAL_COMPARTMENTS,
    CarrierPosition,
)
from medicine_dispenser.domain.models.compartment import RemovableCompartment


@dataclass(frozen=True, slots=True)
class CompartmentPlacement:
    """Current installed location of one removable compartment."""

    compartment_id: str
    carrier_position: CarrierPosition

    def __post_init__(self) -> None:
        normalized = RemovableCompartment(self.compartment_id).c_id
        object.__setattr__(self, "compartment_id", normalized)


def validate_placements(
    placements: Iterable[CompartmentPlacement],
) -> tuple[CompartmentPlacement, ...]:
    """Validate the V3 operational placement invariants and return a stable tuple."""

    values = tuple(placements)

    if len(values) > MAX_OPERATIONAL_COMPARTMENTS:
        raise PlacementInvariantError(
            f"At most {MAX_OPERATIONAL_COMPARTMENTS} compartments may be installed operationally."
        )

    compartment_ids = [placement.compartment_id for placement in values]
    if len(compartment_ids) != len(set(compartment_ids)):
        raise PlacementInvariantError("A compartment may occupy only one carrier position.")

    position_indexes = [placement.carrier_position.index for placement in values]
    if len(position_indexes) != len(set(position_indexes)):
        raise PlacementInvariantError("A carrier position may contain only one compartment.")

    return values
