"""Release assignments only for truly terminal events that cannot resume.

BLOCKED is intentionally excluded: a blocked dose can be recoverable (for example a
pre-gate confirmation timeout) and must retain its Container assignment until an
explicit terminal/abandon transition occurs. Releases are audited in the same UoW.
"""

from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import ScheduledDoseState
from medicine_dispenser.domain.models import SYSTEM_ACTOR, SystemEvent
from medicine_dispenser.ports.clock_port import ClockPort

_TERMINAL_RELEASE_STATES = {
    ScheduledDoseState.MISSED,
    ScheduledDoseState.CANCELLED,
    ScheduledDoseState.FAILED,
}


class AssignmentReleaseService:
    def __init__(
        self,
        unit_of_work_factory: UnitOfWorkFactory,
        clock: ClockPort,
    ) -> None:
        self._uow_factory = unit_of_work_factory
        self._clock = clock

    def release_terminal_assignments(self) -> tuple[int, ...]:
        """Release only assignments for irrecoverably terminal events.

        This sweep is a defensive reconciliation path. Workflows that transition an
        event to a terminal state should prefer releasing the assignment in their own
        transaction. Every defensive release is nevertheless audit-recorded.
        """

        released: list[int] = []
        with self._uow_factory() as uow:
            for assignment in tuple(uow.dose_assignments.list_all()):
                dose = uow.scheduled_doses.get(assignment.scheduled_dose_id)
                if dose is not None and dose.state not in _TERMINAL_RELEASE_STATES:
                    continue
                uow.dose_assignments.delete_for_dose(assignment.scheduled_dose_id)
                released.append(assignment.assignment_id)
                uow.events.save_system_event(
                    SystemEvent(
                        system_event_id=uow.events.next_system_event_id(),
                        event_type="DOSE_ASSIGNMENT_RELEASED",
                        occurred_at=self._clock.now(),
                        actor=SYSTEM_ACTOR,
                        details={
                            "assignment_id": str(assignment.assignment_id),
                            "scheduled_dose_id": str(assignment.scheduled_dose_id),
                            "container_id": assignment.container_id,
                            "reason": "MISSING_DOSE" if dose is None else dose.state.value,
                            "due_at": "" if dose is None else dose.due_at.isoformat(),
                        },
                    )
                )
            uow.commit()
        return tuple(released)
