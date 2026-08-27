from datetime import UTC, date, datetime, time

from medicine_dispenser.application.dispense_event_materializer import (
    OccurrenceWithSchedule,
    materialize_device_dispense_events,
)
from medicine_dispenser.domain.enums import DispenseGroupingMode
from medicine_dispenser.domain.models import DispenseGroupingDecision, Schedule, ScheduledDose


def _schedule(schedule_id: int, medication_id: int, quantity: int = 1) -> Schedule:
    return Schedule(
        schedule_id,
        1,
        medication_id,
        quantity,
        time(8, 0),
        "DAILY",
        date(2026, 8, 25),
        "UTC",
    )


def test_explicit_separate_decision_overrides_exact_time_legacy_grouping() -> None:
    due = datetime(2026, 8, 26, 8, 0, tzinfo=UTC)
    occurrences = (
        OccurrenceWithSchedule(ScheduledDose(1, 1, due), _schedule(1, 101)),
        OccurrenceWithSchedule(ScheduledDose(2, 2, due), _schedule(2, 202)),
    )
    decisions = (
        DispenseGroupingDecision(
            1,
            1,
            (2,),
            "med-202-alone",
            DispenseGroupingMode.SEPARATE,
            date(2026, 8, 25),
        ),
    )

    events = materialize_device_dispense_events(occurrences, decisions)

    assert len(events) == 2
    assert {event.scheduled_dose_ids for event in events} == {(1,), (2,)}


def test_explicit_together_decision_groups_same_time_occurrences() -> None:
    due = datetime(2026, 8, 26, 8, 0, tzinfo=UTC)
    occurrences = (
        OccurrenceWithSchedule(ScheduledDose(1, 1, due), _schedule(1, 101, 2)),
        OccurrenceWithSchedule(ScheduledDose(2, 2, due), _schedule(2, 202, 1)),
    )
    decisions = (
        DispenseGroupingDecision(
            1,
            1,
            (1, 2),
            "morning",
            DispenseGroupingMode.TOGETHER,
            date(2026, 8, 25),
        ),
    )

    events = materialize_device_dispense_events(occurrences, decisions)

    assert len(events) == 1
    assert [(item.medication_id, item.quantity) for item in events[0].items] == [(101, 2), (202, 1)]
