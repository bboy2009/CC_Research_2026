"""Generate concrete ScheduledDose occurrences from medication schedules."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from threading import RLock
from zoneinfo import ZoneInfo

from medicine_dispenser.application.errors import ApplicationValidationError
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import ScheduledDoseState
from medicine_dispenser.domain.models import Schedule, ScheduledDose
from medicine_dispenser.ports.clock_port import ClockPort


@dataclass(frozen=True, slots=True)
class SchedulingResult:
    """Result of one scheduling evaluation."""

    evaluated_at: datetime
    created_dose_ids: tuple[int, ...]


class SchedulingService:
    """Create due ScheduledDose occurrences using a ClockPort.

    M4 supports ONCE, DAILY and WEEKLY recurrence rules. The service backfills
    recent recurring dates so a short application outage does not erase the fact
    that a dose became due. Recovery policy for long outages remains a later
    resilience concern.
    """

    _BACKFILL_DAYS = 7

    def __init__(self, unit_of_work_factory: UnitOfWorkFactory, clock: ClockPort) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._clock = clock
        self._lock = RLock()

    def generate_due_occurrences(self) -> SchedulingResult:
        with self._lock:
            now = self._clock.now().astimezone(UTC)
            created: list[int] = []

            with self._unit_of_work_factory() as uow:
                next_id = uow.scheduled_doses.next_id()
                for schedule in uow.schedules.list_all():
                    if not schedule.active:
                        continue
                    for due_at in self._due_instants(schedule, now):
                        if (
                            uow.scheduled_doses.get_for_schedule_due_at(
                                schedule.schedule_id, due_at
                            )
                            is not None
                        ):
                            continue
                        uow.scheduled_doses.save(
                            ScheduledDose(
                                scheduled_dose_id=next_id,
                                schedule_id=schedule.schedule_id,
                                due_at=due_at,
                                state=ScheduledDoseState.SCHEDULED,
                            )
                        )
                        created.append(next_id)
                        next_id += 1
                uow.commit()

            return SchedulingResult(
                evaluated_at=now,
                created_dose_ids=tuple(created),
            )

    def _due_instants(self, schedule: Schedule, now_utc: datetime) -> tuple[datetime, ...]:
        zone = ZoneInfo(schedule.timezone)
        local_now = now_utc.astimezone(zone)
        rule = schedule.recurrence_rule.strip().upper()

        if rule not in {"ONCE", "DAILY", "WEEKLY"}:
            raise ApplicationValidationError(
                f"Unsupported recurrence_rule {schedule.recurrence_rule!r}; "
                "M4 supports ONCE, DAILY and WEEKLY."
            )

        candidate_dates: tuple[date, ...]

        if rule == "ONCE":
            candidate_dates = (schedule.start_date,)
        else:
            first_date = max(
                schedule.start_date,
                local_now.date() - timedelta(days=self._BACKFILL_DAYS),
            )
            candidate_dates = tuple(
                first_date + timedelta(days=offset)
                for offset in range((local_now.date() - first_date).days + 1)
            )

        due_instants: list[datetime] = []
        for candidate in candidate_dates:
            if not self._date_is_eligible(schedule, candidate, rule):
                continue
            local_due = datetime.combine(candidate, schedule.time_of_day, tzinfo=zone)
            due_at = local_due.astimezone(UTC)
            if due_at <= now_utc:
                due_instants.append(due_at)
        return tuple(due_instants)

    @staticmethod
    def _date_is_eligible(schedule: Schedule, candidate: date, rule: str) -> bool:
        if candidate < schedule.start_date:
            return False
        if schedule.end_date is not None and candidate > schedule.end_date:
            return False
        if rule == "ONCE":
            return candidate == schedule.start_date
        if rule == "DAILY":
            return True
        return candidate.weekday() == schedule.start_date.weekday()
