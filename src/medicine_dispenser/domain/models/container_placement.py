"""Dynamic mapping between Container identity and rotating Carrier Slots."""

from collections.abc import Iterable
from dataclasses import dataclass

from medicine_dispenser.domain.enums import ContainerPlacementTrust, IdentityProvenance
from medicine_dispenser.domain.errors import PlacementInvariantError
from medicine_dispenser.domain.models.carousel import MAX_OPERATIONAL_CONTAINERS, CarrierSlot
from medicine_dispenser.domain.models.container import Container


@dataclass(frozen=True, slots=True, init=False)
class ContainerPlacement:
    container_id: str
    carrier_slot: CarrierSlot
    trust: ContainerPlacementTrust
    identity_provenance: IdentityProvenance

    def __init__(
        self,
        container_id: str | None = None,
        carrier_slot: CarrierSlot | None = None,
        trust: ContainerPlacementTrust = ContainerPlacementTrust.ASSERTED,
        identity_provenance: IdentityProvenance = IdentityProvenance.ASSERTED,
        *,
        compartment_id: str | None = None,
        carrier_position: CarrierSlot | None = None,
    ) -> None:
        """Canonical constructor with explicit M0-M6 keyword compatibility."""
        resolved_id = container_id if container_id is not None else compartment_id
        resolved_slot = carrier_slot if carrier_slot is not None else carrier_position
        if resolved_id is None or resolved_slot is None:
            raise TypeError("container_id and carrier_slot are required")
        object.__setattr__(self, "container_id", Container(resolved_id).container_id)
        object.__setattr__(self, "carrier_slot", resolved_slot)
        object.__setattr__(self, "trust", trust)
        object.__setattr__(self, "identity_provenance", identity_provenance)

    @property
    def compartment_id(self) -> str:
        return self.container_id

    @property
    def carrier_position(self) -> CarrierSlot:
        return self.carrier_slot


def validate_container_placements(
    placements: Iterable[ContainerPlacement],
) -> tuple[ContainerPlacement, ...]:
    values = tuple(placements)
    if len(values) > MAX_OPERATIONAL_CONTAINERS:
        raise PlacementInvariantError(
            f"At most {MAX_OPERATIONAL_CONTAINERS} Containers may be installed operationally."
        )
    ids = [p.container_id for p in values]
    if len(ids) != len(set(ids)):
        raise PlacementInvariantError("A Container may occupy only one Carrier Slot.")
    slots = [p.carrier_slot.index for p in values]
    if len(slots) != len(set(slots)):
        raise PlacementInvariantError("A Carrier Slot may contain only one Container.")
    return values


validate_placements = validate_container_placements
