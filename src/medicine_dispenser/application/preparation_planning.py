"""M6.6 preparation planning, event detail and Container assignment workflow."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from medicine_dispenser.application.dispense_event_materializer import (
    OccurrenceWithSchedule,
    materialize_device_dispense_events,
)
from medicine_dispenser.application.errors import (
    ApplicationConflictError,
    ApplicationNotFoundError,
    ApplicationValidationError,
)
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import (
    ContainerContentValidity,
    ScheduledDoseState,
    StorageAcceptanceOutcome,
)
from medicine_dispenser.domain.models import (
    ActorContext,
    Container,
    ContainerPreparationItem,
    ContainerPreparationPlan,
    DeviceDispenseEvent,
    DispenseItem,
    DoseAssignment,
    Schedule,
    ScheduledDose,
    SystemEvent,
)
from medicine_dispenser.ports import UnitOfWork

_TERMINAL_STATES = frozenset(
    {
        ScheduledDoseState.COLLECTED,
        ScheduledDoseState.NOT_COLLECTED,
        ScheduledDoseState.AMBIGUOUS_PICKUP,
        ScheduledDoseState.FAILED,
        ScheduledDoseState.CANCELLED,
    }
)


@dataclass(frozen=True, slots=True)
class PreparationMedicationView:
    medication_id: int
    medication_name: str
    strength: str | None
    form: str | None
    quantity: int
    notes: str | None
    meal_context: str | None


@dataclass(frozen=True, slots=True)
class PreparationTimeSlotView:
    event_key: str
    due_at: datetime
    scheduled_dose_ids: tuple[int, ...]
    items: tuple[PreparationMedicationView, ...]
    meal_context: str | None
    assigned_container_id: str | None
    readiness: str


@dataclass(frozen=True, slots=True)
class PreparationContainerView:
    container_id: str
    state: str
    selectable: bool
    selected: bool
    linked_event_key: str | None
    preparation_due_at: datetime | None
    medication_names: tuple[str, ...]
    base_position: str | None


@dataclass(frozen=True, slots=True)
class PreparationDetailView:
    event: PreparationTimeSlotView
    containers: tuple[PreparationContainerView, ...]


@dataclass(frozen=True, slots=True)
class PreparationSaveResult:
    preparation_id: int
    event_key: str
    container_id: str | None
    assigned: bool


def _canonical(items: tuple[DispenseItem, ...]) -> tuple[tuple[int, int], ...]:
    return tuple(sorted((item.medication_id, item.quantity) for item in items))


def effective_event_items(
    uow: UnitOfWork,
    event: DeviceDispenseEvent,
) -> tuple[DispenseItem, ...]:
    """Return caregiver-confirmed event contents when an active preparation exists."""

    plan = uow.preparation_plans.get_by_event_key(event.event_key)
    if plan is None or not plan.active:
        return event.items
    planned = tuple(
        DispenseItem(medication_id=item.medication_id, quantity=item.quantity)
        for item in uow.preparation_plans.list_items(plan.preparation_id)
    )
    return planned or event.items


def with_effective_event_items(
    uow: UnitOfWork,
    event: DeviceDispenseEvent,
) -> DeviceDispenseEvent:
    items = effective_event_items(uow, event)
    if items == event.items:
        return event
    return DeviceDispenseEvent(
        event_key=event.event_key,
        due_at=event.due_at,
        scheduled_dose_ids=event.scheduled_dose_ids,
        items=items,
    )


class PreparationPlanningService:
    """Persist preparation intent while deriving readiness from canonical state."""

    def __init__(self, unit_of_work_factory: UnitOfWorkFactory) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    @staticmethod
    def _schedule_due_at(schedule: Schedule, target_date: date) -> datetime | None:
        if not schedule.active or target_date < schedule.start_date:
            return None
        if schedule.end_date is not None and target_date > schedule.end_date:
            return None
        rule = schedule.recurrence_rule.strip().upper()
        if rule == "ONCE" and target_date != schedule.start_date:
            return None
        if rule == "WEEKLY" and target_date.weekday() != schedule.start_date.weekday():
            return None
        if rule not in {"ONCE", "DAILY", "WEEKLY"}:
            return None
        local_due = datetime.combine(
            target_date,
            schedule.time_of_day,
            tzinfo=ZoneInfo(schedule.timezone),
        )
        return local_due.astimezone(UTC)

    def _events_for_date(
        self,
        uow: UnitOfWork,
        target_date: date,
        *,
        persist_occurrences: bool,
    ) -> tuple[DeviceDispenseEvent, ...]:
        occurrences: list[OccurrenceWithSchedule] = []
        next_id = uow.scheduled_doses.next_id()
        synthetic_id = 1_000_000_000
        for schedule in uow.schedules.list_all():
            due_at = self._schedule_due_at(schedule, target_date)
            if due_at is None:
                continue
            dose = uow.scheduled_doses.get_for_schedule_due_at(schedule.schedule_id, due_at)
            if dose is None:
                dose = ScheduledDose(
                    scheduled_dose_id=next_id if persist_occurrences else synthetic_id,
                    schedule_id=schedule.schedule_id,
                    due_at=due_at,
                    state=ScheduledDoseState.SCHEDULED,
                )
                if persist_occurrences:
                    uow.scheduled_doses.save(dose)
                    next_id += 1
                else:
                    synthetic_id += 1
            occurrences.append(OccurrenceWithSchedule(dose=dose, schedule=schedule))
        events = materialize_device_dispense_events(
            tuple(occurrences),
            tuple(uow.grouping_decisions.list_all()),
        )
        return tuple(with_effective_event_items(uow, event) for event in events)

    def month_has_events(self, *, year: int, month: int) -> tuple[date, ...]:
        """Return every date in a month that has a projected dispense event.

        Projection is calculated from schedules for the requested month, so lifetime
        prescriptions do not disappear behind a fixed frontend horizon.
        """

        if month < 1 or month > 12:
            raise ApplicationValidationError("month must be between 1 and 12")
        first = date(year, month, 1)
        next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
        with self._unit_of_work_factory() as uow:
            result: list[date] = []
            current = first
            while current < next_month:
                if self._events_for_date(uow, current, persist_occurrences=False):
                    result.append(current)
                current = date.fromordinal(current.toordinal() + 1)
            return tuple(result)

    def time_slots(self, target_date: date) -> tuple[PreparationTimeSlotView, ...]:
        with self._unit_of_work_factory() as uow:
            events = self._events_for_date(uow, target_date, persist_occurrences=True)
            views = tuple(self._event_view(uow, event) for event in events)
            uow.commit()
            return views

    def detail(self, event_key: str) -> PreparationDetailView:
        with self._unit_of_work_factory() as uow:
            event = self._find_event(uow, event_key)
            return PreparationDetailView(
                event=self._event_view(uow, event),
                containers=self._container_views(uow, event_key),
            )

    def save(
        self,
        *,
        event_key: str,
        items: tuple[tuple[int, int], ...],
        container_id: str | None,
        actor_id: str,
        actor_role: str,
    ) -> PreparationSaveResult:
        if not items:
            raise ApplicationValidationError("A preparation must contain at least one medication.")
        if len({medication_id for medication_id, _ in items}) != len(items):
            raise ApplicationValidationError("Medication IDs must be unique in one preparation.")
        if any(medication_id <= 0 or quantity <= 0 for medication_id, quantity in items):
            raise ApplicationValidationError(
                "Medication IDs and quantities must be positive integers."
            )

        with self._unit_of_work_factory() as uow:
            event = self._find_event(uow, event_key)
            for medication_id, _ in items:
                medication = uow.medications.get(medication_id)
                if medication is None:
                    raise ApplicationNotFoundError(f"Medication {medication_id} was not found.")
                if not medication.active:
                    raise ApplicationConflictError(f"Medication {medication_id} is inactive.")

            existing = uow.preparation_plans.get_by_event_key(event_key)
            preparation_id = (
                uow.preparation_plans.next_id() if existing is None else existing.preparation_id
            )
            normalized_container: str | None = None
            if container_id is not None:
                normalized_container = self._validate_container_selection(
                    uow,
                    container_id=container_id,
                    event=event,
                )

            for dose_id in event.scheduled_dose_ids:
                uow.dose_assignments.delete_for_dose(dose_id)

            if normalized_container is not None:
                if uow.containers.get(normalized_container) is None:
                    uow.containers.save(Container(normalized_container))
                actor = ActorContext(actor_id=actor_id, role=actor_role)
                for dose_id in event.scheduled_dose_ids:
                    uow.dose_assignments.save(
                        DoseAssignment(
                            assignment_id=uow.dose_assignments.next_id(),
                            scheduled_dose_id=dose_id,
                            container_id=normalized_container,
                            actor=actor,
                            assignment_source="PREPARATION_PLAN",
                        )
                    )

            plan = ContainerPreparationPlan(
                preparation_id=preparation_id,
                event_key=event.event_key,
                due_at=event.due_at,
                container_id=normalized_container,
                active=True,
            )
            uow.preparation_plans.save(plan)
            uow.preparation_plans.replace_items(
                preparation_id,
                tuple(
                    ContainerPreparationItem(
                        preparation_id=preparation_id,
                        medication_id=medication_id,
                        quantity=quantity,
                    )
                    for medication_id, quantity in sorted(items)
                ),
            )
            uow.events.save_system_event(
                SystemEvent(
                    system_event_id=uow.events.next_system_event_id(),
                    event_type="PREPARATION_PLAN_SAVED",
                    occurred_at=datetime.now(UTC),
                    details={
                        "preparation_id": str(preparation_id),
                        "event_key": event.event_key,
                        "due_at": event.due_at.isoformat(),
                        "container_id": normalized_container or "",
                        "items": ",".join(
                            f"{medication_id}:{quantity}"
                            for medication_id, quantity in sorted(items)
                        ),
                    },
                    actor=ActorContext(actor_id=actor_id, role=actor_role),
                )
            )
            uow.commit()
            return PreparationSaveResult(
                preparation_id=preparation_id,
                event_key=event.event_key,
                container_id=normalized_container,
                assigned=normalized_container is not None,
            )

    def _validate_container_selection(
        self,
        uow: UnitOfWork,
        *,
        container_id: str,
        event: DeviceDispenseEvent,
    ) -> str:
        normalized = Container(container_id).container_id
        try:
            number = int(normalized.removeprefix("C-"))
        except ValueError as error:
            raise ApplicationValidationError(
                "Container must be one of C-1 through C-12."
            ) from error
        if not 1 <= number <= 12:
            raise ApplicationValidationError("Container must be one of C-1 through C-12.")

        if uow.placements.get_for_container(normalized) is not None:
            raise ApplicationConflictError(
                f"Container {normalized} is already inserted and cannot be selected "
                "for a new preparation."
            )

        event_ids = set(event.scheduled_dose_ids)
        for assignment in uow.dose_assignments.list_all():
            if assignment.container_id != normalized:
                continue
            dose = uow.scheduled_doses.get(assignment.scheduled_dose_id)
            if (
                dose is not None
                and dose.scheduled_dose_id not in event_ids
                and dose.state not in _TERMINAL_STATES
            ):
                raise ApplicationConflictError(
                    f"Container {normalized} is already assigned to another preparation."
                )
        return normalized

    def _find_event(self, uow: UnitOfWork, event_key: str) -> DeviceDispenseEvent:
        schedules = {schedule.schedule_id: schedule for schedule in uow.schedules.list_all()}
        occurrences = tuple(
            OccurrenceWithSchedule(dose=dose, schedule=schedules[dose.schedule_id])
            for dose in uow.scheduled_doses.list_all()
            if dose.schedule_id in schedules and dose.state not in _TERMINAL_STATES
        )
        events = materialize_device_dispense_events(
            occurrences,
            tuple(uow.grouping_decisions.list_all()),
        )
        selected = next((event for event in events if event.event_key == event_key), None)
        if selected is None:
            raise ApplicationNotFoundError("Preparation event was not found.")
        return with_effective_event_items(uow, selected)

    def _event_view(
        self,
        uow: UnitOfWork,
        event: DeviceDispenseEvent,
    ) -> PreparationTimeSlotView:
        assignments = tuple(
            assignment
            for dose_id in event.scheduled_dose_ids
            if (assignment := uow.dose_assignments.get_for_dose(dose_id)) is not None
        )
        assigned_ids = {assignment.container_id for assignment in assignments}
        assigned_container = next(iter(assigned_ids), None) if len(assigned_ids) == 1 else None
        readiness = "NOT_PREPARED"
        if assigned_container is not None:
            container = uow.containers.get(assigned_container)
            placement = uow.placements.get_for_container(assigned_container)
            actual = tuple(
                DispenseItem(item.medication_id, item.quantity)
                for item in uow.container_medications.list_for_container(assigned_container)
            )
            if (
                container is not None
                and placement is not None
                and container.content_validity is ContainerContentValidity.MATCHED
                and container.storage_outcome is StorageAcceptanceOutcome.ACCEPTED_ASSIGNED
                and _canonical(actual) == _canonical(event.items)
            ):
                readiness = "READY"
            elif placement is not None:
                readiness = "INSERTED_NOT_READY"
            else:
                readiness = "ASSIGNED"

        schedule_by_medication: dict[int, Schedule] = {}
        for dose_id in event.scheduled_dose_ids:
            dose = uow.scheduled_doses.get(dose_id)
            if dose is None:
                continue
            schedule = uow.schedules.get(dose.schedule_id)
            if schedule is not None:
                schedule_by_medication.setdefault(schedule.medication_id, schedule)

        item_views: list[PreparationMedicationView] = []
        for item in event.items:
            medication = uow.medications.get(item.medication_id)
            schedule = schedule_by_medication.get(item.medication_id)
            notes: str | None = None
            meal_context: str | None = None
            if schedule is not None and schedule.prescription_id is not None:
                prescription = uow.prescriptions.get(schedule.prescription_id)
                if prescription is not None:
                    notes = prescription.instructions
                    meal_context = self._meal_context(
                        uow, schedule, prescription.frequency, prescription.meal_relationship
                    )
            item_views.append(
                PreparationMedicationView(
                    medication_id=item.medication_id,
                    medication_name=(
                        medication.name
                        if medication is not None
                        else f"Medication #{item.medication_id}"
                    ),
                    strength=None if medication is None else medication.strength,
                    form=None if medication is None else medication.form,
                    quantity=item.quantity,
                    notes=notes,
                    meal_context=meal_context,
                )
            )
        contexts = tuple(sorted({item.meal_context for item in item_views if item.meal_context}))
        event_context = (
            contexts[0] if len(contexts) == 1 else ("Mixed meal timing" if contexts else None)
        )
        return PreparationTimeSlotView(
            event_key=event.event_key,
            due_at=event.due_at,
            scheduled_dose_ids=event.scheduled_dose_ids,
            items=tuple(item_views),
            meal_context=event_context,
            assigned_container_id=assigned_container,
            readiness=readiness,
        )

    @staticmethod
    def _meal_context(
        uow: UnitOfWork,
        schedule: Schedule,
        frequency: str,
        relationship: str,
    ) -> str | None:
        relation = relationship.strip().upper()
        if relation not in {"BEFORE_MEAL", "AFTER_MEAL"}:
            return None
        meal = "meal"
        if schedule.prescription_id is not None:
            sibling_times = sorted(
                item.time_of_day
                for item in uow.schedules.list_all()
                if item.active and item.prescription_id == schedule.prescription_id
            )
            try:
                index = sibling_times.index(schedule.time_of_day)
            except ValueError:
                index = 0
            mapping = {
                "ONCE_DAILY": ("breakfast",),
                "TWICE_DAILY": ("breakfast", "dinner"),
                "THREE_TIMES_DAILY": ("breakfast", "lunch", "dinner"),
            }.get(frequency.strip().upper())
            if mapping is not None and index < len(mapping):
                meal = mapping[index]
        prefix = "Before" if relation == "BEFORE_MEAL" else "After"
        return f"{prefix} {meal}"

    def _container_views(
        self,
        uow: UnitOfWork,
        current_event_key: str,
    ) -> tuple[PreparationContainerView, ...]:
        schedules = {schedule.schedule_id: schedule for schedule in uow.schedules.list_all()}
        occurrences = tuple(
            OccurrenceWithSchedule(dose=dose, schedule=schedules[dose.schedule_id])
            for dose in uow.scheduled_doses.list_all()
            if dose.schedule_id in schedules and dose.state not in _TERMINAL_STATES
        )
        events = tuple(
            with_effective_event_items(uow, event)
            for event in materialize_device_dispense_events(
                occurrences,
                tuple(uow.grouping_decisions.list_all()),
            )
        )
        event_by_dose: dict[int, DeviceDispenseEvent] = {}
        for event in events:
            for dose_id in event.scheduled_dose_ids:
                event_by_dose[dose_id] = event

        assignments_by_container: dict[str, list[DoseAssignment]] = defaultdict(list)
        for assignment in uow.dose_assignments.list_all():
            dose = uow.scheduled_doses.get(assignment.scheduled_dose_id)
            if dose is not None and dose.state not in _TERMINAL_STATES:
                assignments_by_container[assignment.container_id].append(assignment)

        pose = uow.carousel.get()
        current_plan = uow.preparation_plans.get_by_event_key(current_event_key)
        selected_id = None if current_plan is None else current_plan.container_id
        result: list[PreparationContainerView] = []
        for number in range(1, 13):
            container_id = f"C-{number}"
            placement = uow.placements.get_for_container(container_id)
            assignments = assignments_by_container.get(container_id, [])
            linked_events: dict[str, DeviceDispenseEvent] = {}
            for assignment in assignments:
                linked_candidate = event_by_dose.get(assignment.scheduled_dose_id)
                if linked_candidate is not None:
                    linked_events[linked_candidate.event_key] = linked_candidate
            linked = sorted(linked_events.values(), key=lambda item: (item.due_at, item.event_key))
            linked_event = linked[0] if linked else None
            if linked_event is not None and placement is not None:
                state = "ASSIGNED_INSERTED"
            elif linked_event is not None:
                state = "ASSIGNED"
            else:
                state = "UNASSIGNED"

            selectable = state == "UNASSIGNED" and placement is None
            base_position = None
            if state == "ASSIGNED_INSERTED" and placement is not None and pose is not None:
                base_position = pose.base_position_for_slot(placement.carrier_slot).value
            medication_names: tuple[str, ...] = ()
            if linked_event is not None:
                names = []
                for item in linked_event.items:
                    medication = uow.medications.get(item.medication_id)
                    names.append(
                        medication.name
                        if medication is not None
                        else f"Medication #{item.medication_id}"
                    )
                medication_names = tuple(names)
            result.append(
                PreparationContainerView(
                    container_id=container_id,
                    state=state,
                    selectable=selectable,
                    selected=container_id == selected_id,
                    linked_event_key=None if linked_event is None else linked_event.event_key,
                    preparation_due_at=None if linked_event is None else linked_event.due_at,
                    medication_names=medication_names,
                    base_position=base_position,
                )
            )
        return tuple(result)
