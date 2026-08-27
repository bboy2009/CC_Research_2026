from datetime import UTC, date, datetime, time

import pytest

from medicine_dispenser.application.dispense_event_materializer import (
    OccurrenceWithSchedule,
    materialize_device_dispense_events,
)
from medicine_dispenser.domain.enums import DispenseGroupingMode
from medicine_dispenser.domain.models import DispenseGroupingDecision, Schedule, ScheduledDose


def _schedule(schedule_id: int) -> Schedule:
    return Schedule(
        schedule_id=schedule_id,
        patient_id=1,
        medication_id=schedule_id,
        quantity=1,
        time_of_day=time(6, 0),
        recurrence_rule="DAILY",
        start_date=date(2026, 8, 26),
        timezone="Asia/Jakarta",
    )


def test_grouping_effective_from_uses_schedule_local_date() -> None:
    schedule = _schedule(1)
    # 23:00 UTC on Aug 25 is 06:00 Aug 26 in Jakarta.
    dose = ScheduledDose(1, 1, datetime(2026, 8, 25, 23, 0, tzinfo=UTC))
    decision = DispenseGroupingDecision(
        1,
        1,
        (1,),
        "morning",
        DispenseGroupingMode.SEPARATE,
        date(2026, 8, 26),
    )

    events = materialize_device_dispense_events(
        (OccurrenceWithSchedule(dose, schedule),),
        (decision,),
    )

    assert "separate:1" in events[0].event_key


def test_conflicting_active_grouping_decisions_fail_deterministically() -> None:
    schedule = _schedule(1)
    dose = ScheduledDose(1, 1, datetime(2026, 8, 26, 1, 0, tzinfo=UTC))
    decisions = (
        DispenseGroupingDecision(1, 1, (1,), "a", DispenseGroupingMode.TOGETHER, date(2026, 8, 26)),
        DispenseGroupingDecision(2, 1, (1,), "b", DispenseGroupingMode.SEPARATE, date(2026, 8, 26)),
    )

    with pytest.raises(ValueError, match="Conflicting active"):
        materialize_device_dispense_events((OccurrenceWithSchedule(dose, schedule),), decisions)
