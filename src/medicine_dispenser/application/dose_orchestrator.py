"""Application-level orchestration for scheduling, presentation and pickup."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import RLock

from medicine_dispenser.application.assignment_release import AssignmentReleaseService
from medicine_dispenser.application.pickup_workflow import PickupWorkflow
from medicine_dispenser.application.scheduled_dose_workflow import ScheduledDoseWorkflow
from medicine_dispenser.application.scheduling_service import SchedulingService
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.models import ActorContext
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
class DoseWorkflowOverview:
    now: datetime
    doses: tuple[DoseStatusItem, ...]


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
                for dose in uow.scheduled_doses.list_all()
            )
        return DoseWorkflowOverview(now=self._clock.now(), doses=items)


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
