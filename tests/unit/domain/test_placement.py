"""Tests for removable-Container placement invariants."""

import pytest

from medicine_dispenser.domain.errors import PlacementInvariantError
from medicine_dispenser.domain.models import (
    CarrierSlot,
    ContainerPlacement,
    validate_container_placements,
)


def test_at_most_eleven_Containers_may_be_installed() -> None:
    placements = [ContainerPlacement(f"C-{index}", CarrierSlot(index)) for index in range(1, 12)]

    assert len(validate_container_placements(placements)) == 11

    placements.append(ContainerPlacement("C-12", CarrierSlot(12)))

    with pytest.raises(PlacementInvariantError, match="At most 11"):
        validate_container_placements(placements)


def test_Container_identity_is_independent_of_carrier_position() -> None:
    first = ContainerPlacement("C-4", CarrierSlot(2))
    moved = ContainerPlacement("C-4", CarrierSlot(9))

    assert first.container_id == moved.container_id == "C-4"
    assert first.carrier_slot != moved.carrier_slot


def test_duplicate_Container_or_position_is_rejected() -> None:
    with pytest.raises(PlacementInvariantError, match="only one Carrier Slot"):
        validate_container_placements(
            (
                ContainerPlacement("C-1", CarrierSlot(1)),
                ContainerPlacement("C-1", CarrierSlot(2)),
            )
        )

    with pytest.raises(PlacementInvariantError, match="only one Container"):
        validate_container_placements(
            (
                ContainerPlacement("C-1", CarrierSlot(1)),
                ContainerPlacement("C-2", CarrierSlot(1)),
            )
        )
