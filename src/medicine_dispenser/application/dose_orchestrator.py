"""Application-level orchestration for scheduling, presentation and pickup."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import RLock

from medicine_dispenser.application.assignment_release import AssignmentReleaseService
from medicine_dispenser.application.dispense_event_materializer import (
    OccurrenceWithSchedule,
    materialize_device_dispense_events,
)
from medicine_dispenser.application.pickup_workflow import PickupWorkflow
from medicine_dispenser.application.scheduled_dose_workflow import ScheduledDoseWorkflow
from medicine_dispenser.application.scheduling_service import SchedulingService
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.models import ActorContext, DeviceDispenseEvent
from medicine_dispenser.ports.clock_port import ClockPort, SimulatedClockControlPort


@dataclass(frozen=True, slots=True)
class DoseOrchestratorResult:
    now: datetime
    created_dose_ids: tuple[int, ...]
    resolved_pickup_ids: tuple[int, ...]
    processed_dose_ids: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class DoseStatusItem:
    scheduled_dose_id: int
    schedule_id: int
    due_at: datetime
    state: str
    container_id: str | None


@dataclass(frozen=True, slots=True)
class DoseEventStatusItem:
    event_key: str
    scheduled_dose_ids: tuple[int, ...]
    due_at: datetime
    state: str
    container_id: str | None


@dataclass(frozen=True, slots=True)
class DoseWorkflowOverview:
    now: datetime
    doses: tuple[DoseStatusItem, ...]
    events: tuple[DoseEventStatusItem, ...]


class DoseOrchestrator:
    """Single entry point used by timer/development API to advance M4 behavior."""

    def __init__(
        self,
        *,
        unit_of_work_factory: UnitOfWorkFactory,
        clock: ClockPort,
        scheduling: SchedulingService,
        scheduled_dose_workflow: ScheduledDoseWorkflow,
        pickup_workflow: PickupWorkflow,
        assignment_release: AssignmentReleaseService | None = None,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._clock = clock
        self._scheduling = scheduling
        self._scheduled_dose_workflow = scheduled_dose_workflow
        self._pickup_workflow = pickup_workflow
        self._assignment_release = assignment_release
        self._lock = RLock()

    def tick(self) -> DoseOrchestratorResult:
        with self._lock:
            scheduling_result = self._scheduling.generate_due_occurrences()
            resolved = self._pickup_workflow.evaluate()
            processed = self._scheduled_dose_workflow.process_due()
            if self._assignment_release is not None:
                self._assignment_release.release_terminal_assignments()
            return DoseOrchestratorResult(
                now=self._clock.now(),
                created_dose_ids=scheduling_result.created_dose_ids,
                resolved_pickup_ids=resolved,
                processed_dose_ids=processed,
            )

    def mark_collected(self, scheduled_dose_id: int, actor: ActorContext) -> int:
        """Record caregiver-confirmed collection without inferring ingestion."""

        with self._lock:
            return self._pickup_workflow.mark_collected(
                scheduled_dose_id=scheduled_dose_id, actor=actor
            )

    def overview(self) -> DoseWorkflowOverview:
        with self._unit_of_work_factory() as uow:
            doses = tuple(uow.scheduled_doses.list_all())
            items = tuple(
                DoseStatusItem(
                    scheduled_dose_id=dose.scheduled_dose_id,
                    schedule_id=dose.schedule_id,
                    due_at=dose.due_at,
                    state=dose.state.value,
                    container_id=(
                        None
                        if (assignment := uow.dose_assignments.get_for_dose(dose.scheduled_dose_id))
                        is None
                        else assignment.container_id
                    ),
                )
                for dose in doses
            )

            by_patient: dict[int, list[OccurrenceWithSchedule]] = defaultdict(list)
            for dose in doses:
                if dose.state.value == "CANCELLED":
                    continue
                schedule = uow.schedules.get(dose.schedule_id)
                if schedule is None:
                    continue
                by_patient[schedule.patient_id].append(
                    OccurrenceWithSchedule(dose=dose, schedule=schedule)
                )

            decisions = tuple(uow.grouping_decisions.list_all())
            materialized: list[DeviceDispenseEvent] = []
            for patient_id, occurrences in by_patient.items():
                patient_decisions = tuple(
                    decision for decision in decisions if decision.patient_id == patient_id
                )
                materialized.extend(
                    materialize_device_dispense_events(
                        tuple(occurrences),
                        patient_decisions,
                    )
                )

            dose_by_id = {dose.scheduled_dose_id: dose for dose in doses}
            events: list[DoseEventStatusItem] = []
            for event in sorted(materialized, key=lambda item: (item.due_at, item.event_key)):
                members = tuple(
                    dose_by_id[dose_id]
                    for dose_id in event.scheduled_dose_ids
                    if dose_id in dose_by_id
                )
                states = {member.state.value for member in members}
                state = next(iter(states)) if len(states) == 1 else "MIXED"
                container_ids = {
                    assignment.container_id
                    for member in members
                    if (assignment := uow.dose_assignments.get_for_dose(
                        member.scheduled_dose_id
                    )) is not None
                }
                container_id = next(iter(container_ids)) if len(container_ids) == 1 else None
                events.append(
                    DoseEventStatusItem(
                        event_key=event.event_key,
                        scheduled_dose_ids=event.scheduled_dose_ids,
                        due_at=event.due_at,
                        state=state,
                        container_id=container_id,
                    )
                )

        return DoseWorkflowOverview(
            now=self._clock.now(),
            doses=items,
            events=tuple(events),
        )


class SimulatedDoseClockService:
    """Development-only simulated-clock control that also runs the scheduler."""

    def __init__(
        self,
        clock: SimulatedClockControlPort,
        orchestrator: DoseOrchestrator,
    ) -> None:
        self._clock = clock
        self._orchestrator = orchestrator

    def advance_minutes(self, minutes: int) -> DoseOrchestratorResult:
        if minutes <= 0:
            raise ValueError("minutes must be greater than zero")
        self._clock.advance(timedelta(minutes=minutes))
        return self._orchestrator.tick()
