"""Tests for removable-compartment placement invariants."""

import pytest

from medicine_dispenser.domain.errors import PlacementInvariantError
from medicine_dispenser.domain.models import (
    CarrierPosition,
    CompartmentPlacement,
    validate_placements,
)


def test_at_most_eleven_compartments_may_be_installed() -> None:
    placements = [
        CompartmentPlacement(f"C-{index}", CarrierPosition(index)) for index in range(1, 12)
    ]

    assert len(validate_placements(placements)) == 11

    placements.append(CompartmentPlacement("C-12", CarrierPosition(12)))

    with pytest.raises(PlacementInvariantError, match="At most 11"):
        validate_placements(placements)


def test_compartment_identity_is_independent_of_carrier_position() -> None:
    first = CompartmentPlacement("C-4", CarrierPosition(2))
    moved = CompartmentPlacement("C-4", CarrierPosition(9))

    assert first.compartment_id == moved.compartment_id == "C-4"
    assert first.carrier_position != moved.carrier_position


def test_duplicate_compartment_or_position_is_rejected() -> None:
    with pytest.raises(PlacementInvariantError, match="only one carrier position"):
        validate_placements(
            (
                CompartmentPlacement("C-1", CarrierPosition(1)),
                CompartmentPlacement("C-1", CarrierPosition(2)),
            )
        )

    with pytest.raises(PlacementInvariantError, match="only one compartment"):
        validate_placements(
            (
                CompartmentPlacement("C-1", CarrierPosition(1)),
                CompartmentPlacement("C-2", CarrierPosition(1)),
            )
        )
