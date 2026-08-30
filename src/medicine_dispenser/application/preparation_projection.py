"""Authoritative M6.5 preparation/readiness projections and invalidation."""

from dataclasses import dataclass
from datetime import datetime

from medicine_dispenser.application.dispense_event_materializer import (
    OccurrenceWithSchedule,
    materialize_device_dispense_events,
)
from medicine_dispenser.application.preparation_planning import with_effective_event_items
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import ContainerContentValidity
from medicine_dispenser.domain.models import Container, DispenseItem


@dataclass(frozen=True, slots=True)
class PreparationEventView:
    event_key: str
    due_at: datetime
    items: tuple[DispenseItem, ...]
    scheduled_dose_ids: tuple[int, ...]
    assigned_container_id: str | None
    readiness: str


def _canonical(items: tuple[DispenseItem, ...]) -> tuple[tuple[int, int], ...]:
    return tuple(sorted((item.medication_id, item.quantity) for item in items))


class PreparationProjectionService:
    """Derive event readiness from source-of-truth schedules, assignments and contents."""

    def __init__(self, unit_of_work_factory: UnitOfWorkFactory) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    def events(self, *, now: datetime | None = None) -> tuple[PreparationEventView, ...]:
        with self._unit_of_work_factory() as uow:
            doses = tuple(
                dose for dose in uow.scheduled_doses.list_all() if now is None or dose.due_at >= now
            )
            schedules = {schedule.schedule_id: schedule for schedule in uow.schedules.list_all()}
            occurrences = tuple(
                OccurrenceWithSchedule(dose=dose, schedule=schedules[dose.schedule_id])
                for dose in doses
                if dose.schedule_id in schedules
            )
            decisions = tuple(uow.grouping_decisions.list_all())
            physical_events = materialize_device_dispense_events(occurrences, decisions)
            result: list[PreparationEventView] = []
            for raw_event in physical_events:
                event = with_effective_event_items(uow, raw_event)
                assignments = [
                    a
                    for dose_id in event.scheduled_dose_ids
                    if (a := uow.dose_assignments.get_for_dose(dose_id)) is not None
                ]
                container_ids = {a.container_id for a in assignments}
                assigned = next(iter(container_ids), None) if len(container_ids) == 1 else None
                readiness = "NOT_PREPARED"
                if assigned is not None:
                    container = uow.containers.get(assigned)
                    placement = uow.placements.get_for_container(assigned)
                    contents = tuple(
                        DispenseItem(item.medication_id, item.quantity)
                        for item in uow.container_medications.list_for_container(assigned)
                    )
                    if (
                        container is not None
                        and placement is not None
                        and container.content_validity is ContainerContentValidity.MATCHED
                        and _canonical(contents) == _canonical(event.items)
                    ):
                        readiness = "READY"
                    else:
                        readiness = "NOT_READY"
                result.append(
                    PreparationEventView(
                        event_key=event.event_key,
                        due_at=event.due_at,
                        items=event.items,
                        scheduled_dose_ids=event.scheduled_dose_ids,
                        assigned_container_id=assigned,
                        readiness=readiness,
                    )
                )
            return tuple(result)

    def invalidate_changed_assignments(self, *, now: datetime) -> tuple[str, ...]:
        """Release assignments whose installed Container no longer satisfies an event."""
        invalidated: set[str] = set()
        with self._unit_of_work_factory() as uow:
            schedules = {schedule.schedule_id: schedule for schedule in uow.schedules.list_all()}
            occurrences = tuple(
                OccurrenceWithSchedule(dose=dose, schedule=schedules[dose.schedule_id])
                for dose in uow.scheduled_doses.list_all()
                if dose.due_at >= now and dose.schedule_id in schedules
            )
            events = materialize_device_dispense_events(
                occurrences, tuple(uow.grouping_decisions.list_all())
            )
            for raw_event in events:
                event = with_effective_event_items(uow, raw_event)
                assignments = [
                    a
                    for dose_id in event.scheduled_dose_ids
                    if (a := uow.dose_assignments.get_for_dose(dose_id)) is not None
                ]
                ids = {a.container_id for a in assignments}
                if len(ids) != 1:
                    continue
                container_id = next(iter(ids))
                contents = tuple(
                    DispenseItem(item.medication_id, item.quantity)
                    for item in uow.container_medications.list_for_container(container_id)
                )
                if _canonical(contents) == _canonical(event.items):
                    continue
                for dose_id in event.scheduled_dose_ids:
                    uow.dose_assignments.delete_for_dose(dose_id)
                container = uow.containers.get(container_id)
                if container is not None:
                    uow.containers.save(
                        Container(
                            container.container_id,
                            lifecycle=container.lifecycle,
                            active=container.active,
                            content_validity=ContainerContentValidity.MISMATCHED,
                        )
                    )
                invalidated.add(container_id)
            uow.commit()
        return tuple(sorted(invalidated))
