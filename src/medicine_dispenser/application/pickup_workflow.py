"""Pickup evidence evaluation for compartments presented at Station L."""

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta

from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import (
    CompartmentLifecycle,
    PickupOutcome,
    ScheduledDoseState,
    StationLHandoffState,
)
from medicine_dispenser.domain.models import PickupEvent, RemovableCompartment, SystemEvent
from medicine_dispenser.ports.clock_port import ClockPort
from medicine_dispenser.ports.device_port import DevicePort


class PickupWorkflow:
    """Evaluate pickup/removal evidence without equating collection with ingestion."""

    def __init__(
        self,
        *,
        unit_of_work_factory: UnitOfWorkFactory,
        device: DevicePort,
        clock: ClockPort,
        pickup_window: timedelta = timedelta(minutes=5),
        on_persistence_changed: Callable[[], None] | None = None,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._device = device
        self._clock = clock
        self._pickup_window = pickup_window
        self._on_persistence_changed = on_persistence_changed

    def evaluate(self) -> tuple[int, ...]:
        """Resolve READY_FOR_PICKUP doses when evidence or timeout permits."""

        now = self._clock.now()
        resolved: list[int] = []
        changed_physical_state = False

        with self._unit_of_work_factory() as uow:
            presentations = tuple(uow.events.list_presentations())
            for dose in uow.scheduled_doses.list_all():
                if dose.state is not ScheduledDoseState.READY_FOR_PICKUP:
                    continue
                assignment = uow.dose_assignments.get_for_dose(dose.scheduled_dose_id)
                if assignment is None:
                    continue
                presentation = next(
                    (
                        item
                        for item in reversed(presentations)
                        if item.scheduled_dose_id == dose.scheduled_dose_id
                    ),
                    None,
                )
                if presentation is None:
                    continue

                handoff = self._device.get_handoff_state()
                outcome: PickupOutcome | None = None
                state: ScheduledDoseState | None = None

                if handoff is StationLHandoffState.EMPTY:
                    outcome = PickupOutcome.COLLECTED
                    state = ScheduledDoseState.COLLECTED
                elif now >= presentation.occurred_at + self._pickup_window:
                    if handoff is StationLHandoffState.FULLY_PRESENT:
                        outcome = PickupOutcome.NOT_COLLECTED
                        state = ScheduledDoseState.NOT_COLLECTED
                    else:
                        outcome = PickupOutcome.AMBIGUOUS
                        state = ScheduledDoseState.AMBIGUOUS_PICKUP

                if outcome is None or state is None:
                    continue

                uow.scheduled_doses.save(replace(dose, state=state))
                uow.events.save_pickup(
                    PickupEvent(
                        pickup_event_id=uow.events.next_pickup_event_id(),
                        scheduled_dose_id=dose.scheduled_dose_id,
                        compartment_id=assignment.compartment_id,
                        outcome=outcome,
                        occurred_at=now,
                    )
                )
                uow.events.save_system_event(
                    SystemEvent(
                        system_event_id=uow.events.next_system_event_id(),
                        event_type="DOSE_PICKUP_RESOLVED",
                        occurred_at=now,
                        details={
                            "scheduled_dose_id": str(dose.scheduled_dose_id),
                            "compartment_id": assignment.compartment_id,
                            "outcome": outcome.value,
                        },
                    )
                )

                if outcome is PickupOutcome.COLLECTED:
                    compartment = uow.compartments.get(assignment.compartment_id)
                    if compartment is not None:
                        uow.compartments.save(
                            RemovableCompartment(
                                compartment.c_id,
                                lifecycle=CompartmentLifecycle.REMOVED,
                                active=compartment.active,
                            )
                        )
                    uow.placements.delete_for_compartment(assignment.compartment_id)
                    changed_physical_state = True

                resolved.append(dose.scheduled_dose_id)
            uow.commit()

        if changed_physical_state and self._on_persistence_changed is not None:
            self._on_persistence_changed()
        return tuple(resolved)
