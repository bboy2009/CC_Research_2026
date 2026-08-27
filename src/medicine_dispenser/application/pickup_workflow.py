"""Pickup evidence and reminders for Containers presented at Base Position L."""

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta

from medicine_dispenser.application.errors import ApplicationNotFoundError
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import (
    AlertSeverity,
    PickupEvidenceSource,
    PickupOutcome,
    PositionLHandoffState,
    ScheduledDoseState,
)
from medicine_dispenser.domain.models import (
    ActorContext,
    Alert,
    PickupEvent,
    ScheduledDose,
    SystemEvent,
)
from medicine_dispenser.ports.clock_port import ClockPort
from medicine_dispenser.ports.device_port import DevicePort
from medicine_dispenser.ports.unit_of_work import UnitOfWork


class PickupWorkflow:
    """Track collection without equating it with medication ingestion.

    Until validated pickup sensing exists, a presented Container is presumed present
    until an authorized user marks it collected. Reminder and ambiguity timers run
    independently of whether another scheduled event needs Base Position L.
    """

    def __init__(
        self,
        *,
        unit_of_work_factory: UnitOfWorkFactory,
        device: DevicePort,
        clock: ClockPort,
        reminder_after_minutes: int = 30,
        ambiguity_timeout_minutes: int = 120,
        sensing_enabled: bool = False,
        on_persistence_changed: Callable[[], None] | None = None,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._device = device
        self._clock = clock
        self._reminder_after = timedelta(minutes=reminder_after_minutes)
        self._ambiguity_timeout = timedelta(minutes=ambiguity_timeout_minutes)
        self._sensing_enabled = sensing_enabled
        self._on_persistence_changed = on_persistence_changed

    def evaluate(self) -> tuple[int, ...]:
        now = self._clock.now()
        changed: list[int] = []
        with self._unit_of_work_factory() as uow:
            presentations = tuple(uow.events.list_presentations())
            alerts = tuple(uow.events.list_alerts())
            for dose in uow.scheduled_doses.list_all():
                if dose.state not in {
                    ScheduledDoseState.DISPENSED,
                    ScheduledDoseState.READY_FOR_PICKUP,
                    ScheduledDoseState.AMBIGUOUS_PICKUP,
                }:
                    continue
                assignment = uow.dose_assignments.get_for_dose(dose.scheduled_dose_id)
                if assignment is None:
                    continue
                presentation = next(
                    (
                        presentation
                        for presentation in reversed(presentations)
                        if presentation.scheduled_dose_id == dose.scheduled_dose_id
                    ),
                    None,
                )
                if presentation is None:
                    continue

                if (
                    self._sensing_enabled
                    and self._device.get_position_l_handoff_state() is PositionLHandoffState.EMPTY
                ):
                    self._record_collected(
                        uow,
                        dose=dose,
                        container_id=assignment.container_id,
                        actor=ActorContext(actor_id="pickup-sensor", role="SYSTEM"),
                        evidence_source=PickupEvidenceSource.SENSED,
                    )
                    changed.append(dose.scheduled_dose_id)
                    continue

                age = now - presentation.occurred_at
                reminder_key = f"PICKUP_REMINDER:{dose.scheduled_dose_id}"
                if age >= self._reminder_after and not any(
                    alert.reason == reminder_key for alert in alerts
                ):
                    uow.events.save_alert(
                        Alert(
                            alert_id=uow.events.next_alert_id(),
                            alert_type="PICKUP_REMINDER",
                            severity=AlertSeverity.WARNING,
                            message=(
                                f"Container {assignment.container_id} is still awaiting collection."
                            ),
                            created_at=now,
                            impact="The presented dose has not been confirmed collected.",
                            reason=reminder_key,
                            device_action="Container remains at the patient-access handoff.",
                            user_action="Collect the Container and mark it Collected.",
                            recovery_target=assignment.container_id,
                        )
                    )

                if (
                    age >= self._ambiguity_timeout
                    and dose.state is not ScheduledDoseState.AMBIGUOUS_PICKUP
                ):
                    uow.scheduled_doses.save(
                        replace(dose, state=ScheduledDoseState.AMBIGUOUS_PICKUP)
                    )
                    uow.events.save_pickup(
                        PickupEvent(
                            pickup_event_id=uow.events.next_pickup_event_id(),
                            scheduled_dose_id=dose.scheduled_dose_id,
                            container_id=assignment.container_id,
                            outcome=PickupOutcome.AMBIGUOUS,
                            occurred_at=now,
                            evidence_source=PickupEvidenceSource.PRESUMED,
                        )
                    )
                    changed.append(dose.scheduled_dose_id)
            uow.commit()

        if changed and self._on_persistence_changed is not None:
            self._on_persistence_changed()
        return tuple(changed)

    def mark_collected(self, *, scheduled_dose_id: int, actor: ActorContext) -> int:
        with self._unit_of_work_factory() as uow:
            dose = uow.scheduled_doses.get(scheduled_dose_id)
            if dose is None:
                raise ApplicationNotFoundError(f"Scheduled dose {scheduled_dose_id} was not found.")
            assignment = uow.dose_assignments.get_for_dose(scheduled_dose_id)
            if assignment is None:
                raise ApplicationNotFoundError(
                    f"Scheduled dose {scheduled_dose_id} has no Container assignment."
                )
            self._record_collected(
                uow,
                dose=dose,
                container_id=assignment.container_id,
                actor=actor,
                evidence_source=PickupEvidenceSource.CAREGIVER_ASSERTED,
            )
            uow.commit()
        if self._on_persistence_changed is not None:
            self._on_persistence_changed()
        return scheduled_dose_id

    def _record_collected(
        self,
        uow: UnitOfWork,
        *,
        dose: ScheduledDose,
        container_id: str,
        actor: ActorContext,
        evidence_source: PickupEvidenceSource,
    ) -> None:
        now = self._clock.now()
        uow.scheduled_doses.save(replace(dose, state=ScheduledDoseState.COLLECTED))
        uow.events.save_pickup(
            PickupEvent(
                pickup_event_id=uow.events.next_pickup_event_id(),
                scheduled_dose_id=dose.scheduled_dose_id,
                container_id=container_id,
                outcome=PickupOutcome.COLLECTED,
                occurred_at=now,
                evidence_source=evidence_source,
                actor=actor,
            )
        )
        uow.events.save_system_event(
            SystemEvent(
                system_event_id=uow.events.next_system_event_id(),
                event_type="DOSE_PICKUP_CONFIRMED",
                occurred_at=now,
                actor=actor,
                details={
                    "scheduled_dose_id": str(dose.scheduled_dose_id),
                    "container_id": container_id,
                    "evidence_source": evidence_source.value,
                },
            )
        )
