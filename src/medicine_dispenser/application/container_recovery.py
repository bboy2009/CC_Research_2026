"""Caregiver-guided recovery for installed Containers that consume capacity."""

from dataclasses import dataclass
from datetime import UTC, datetime

from medicine_dispenser.application.errors import (
    ApplicationConflictError,
    ApplicationNotFoundError,
)
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import (
    BasePosition,
    ContainerContentValidity,
    ContainerLifecycle,
)
from medicine_dispenser.domain.models import ActorContext, Container, SystemEvent
from medicine_dispenser.ports.device_port import DevicePort, PhysicalTrustState


@dataclass(frozen=True, slots=True)
class ContainerRecoveryResult:
    container_id: str
    ejected: bool
    carrier_slot: int


class ContainerRecoveryWorkflow:
    """Eject an ineligible Container so the caregiver can reprepare it.

    The workflow never treats ejection as ingestion. A future reinsertion must use
    the normal Base-Position-L storage-acceptance workflow and a fresh inspection.
    """

    def __init__(
        self,
        *,
        unit_of_work_factory: UnitOfWorkFactory,
        device: DevicePort,
    ) -> None:
        self._uow_factory = unit_of_work_factory
        self._device = device

    def eject_for_reprepare(
        self,
        *,
        container_id: str,
        actor: ActorContext,
    ) -> ContainerRecoveryResult:
        with self._uow_factory() as uow:
            container = uow.containers.get(container_id)
            if container is None:
                raise ApplicationNotFoundError(f"Container {container_id!r} was not found.")
            placement = uow.placements.get_for_container(container.container_id)
            if placement is None:
                raise ApplicationConflictError(
                    f"Container {container.container_id} is not installed in a Carrier Slot."
                )
            carrier_slot = placement.carrier_slot

        status = self._device.get_status()
        if not status.homed or status.physical_trust is not PhysicalTrustState.TRUSTED:
            raise ApplicationConflictError(
                "Device pose is not trusted; HOME or recovery is required before ejection."
            )
        self._device.move_carrier_slot_to_base_position(carrier_slot, BasePosition.L)
        ejected = self._device.eject_carrier_slot_at_position_l(carrier_slot)

        with self._uow_factory() as uow:
            current_placement = uow.placements.get_for_container(container_id)
            if current_placement is None or current_placement.carrier_slot != carrier_slot:
                raise ApplicationConflictError(
                    "Container placement changed during recovery; reconciliation is required."
                )
            uow.dose_assignments.delete_for_container(container_id)
            uow.placements.delete_for_container(container_id)
            current = uow.containers.get(container_id)
            if current is None:
                raise ApplicationNotFoundError(f"Container {container_id!r} was not found.")
            uow.containers.save(
                Container(
                    container_id=current.container_id,
                    lifecycle=ContainerLifecycle.REMOVED,
                    active=current.active,
                    content_validity=ContainerContentValidity.UNKNOWN,
                    storage_outcome=None,
                    storage_reason=None,
                )
            )
            uow.carousel.save(ejected.pose)
            uow.events.save_system_event(
                SystemEvent(
                    system_event_id=uow.events.next_system_event_id(),
                    event_type="CONTAINER_EJECTED_FOR_REPREPARE",
                    occurred_at=datetime.now(UTC),
                    actor=actor,
                    details={
                        "container_id": container_id,
                        "carrier_slot": str(carrier_slot.index),
                    },
                )
            )
            uow.commit()

        return ContainerRecoveryResult(
            container_id=container_id,
            ejected=True,
            carrier_slot=carrier_slot.index,
        )
