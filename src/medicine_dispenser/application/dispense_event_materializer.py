"""Materialize physical dispense events from occurrences plus persisted grouping decisions."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from medicine_dispenser.domain.enums import DispenseGroupingMode
from medicine_dispenser.domain.models import (
    DeviceDispenseEvent,
    DispenseGroupingDecision,
    DispenseItem,
    Schedule,
    ScheduledDose,
)


@dataclass(frozen=True, slots=True)
class OccurrenceWithSchedule:
    dose: ScheduledDose
    schedule: Schedule


def materialize_device_dispense_events(
    occurrences: tuple[OccurrenceWithSchedule, ...],
    decisions: tuple[DispenseGroupingDecision, ...],
) -> tuple[DeviceDispenseEvent, ...]:
    """Create deterministic physical events.

    Exact due_at is necessary but not sufficient. Explicit grouping decisions are
    authoritative. Legacy schedules without grouping metadata retain the historical
    exact-time bundling behaviour until the caregiver supplies an explicit decision.
    """

    active = tuple(decision for decision in decisions if decision.active)

    grouped: dict[tuple[datetime, str], list[OccurrenceWithSchedule]] = defaultdict(list)
    for occurrence in occurrences:
        local_due_date: date = occurrence.dose.due_at.astimezone(
            ZoneInfo(occurrence.schedule.timezone)
        ).date()
        applicable = tuple(
            decision
            for decision in active
            if occurrence.schedule.schedule_id in decision.schedule_ids
            and local_due_date >= decision.effective_from
        )
        if len(applicable) > 1:
            ids = ", ".join(str(item.grouping_decision_id) for item in applicable)
            raise ValueError(
                "Conflicting active dispense-grouping decisions for "
                f"schedule {occurrence.schedule.schedule_id}: {ids}"
            )
        decision = applicable[0] if applicable else None
        if decision is not None:
            if decision.mode is DispenseGroupingMode.TOGETHER:
                key = f"decision:{decision.grouping_key}"
            else:
                key = f"separate:{occurrence.schedule.schedule_id}"
        else:
            key = "legacy:exact-time"
        grouped[(occurrence.dose.due_at, key)].append(occurrence)

    events: list[DeviceDispenseEvent] = []
    for (due_at, group_key), members in sorted(
        grouped.items(), key=lambda item: (item[0][0], item[0][1])
    ):
        quantities: dict[int, int] = defaultdict(int)
        for member in members:
            quantities[member.schedule.medication_id] += member.schedule.quantity
        items = tuple(
            DispenseItem(medication_id=medication_id, quantity=quantity)
            for medication_id, quantity in sorted(quantities.items())
        )
        dose_ids = tuple(sorted(member.dose.scheduled_dose_id for member in members))
        events.append(
            DeviceDispenseEvent(
                event_key=f"{due_at.isoformat()}::{group_key}",
                due_at=due_at,
                scheduled_dose_ids=dose_ids,
                items=items,
            )
        )
    return tuple(events)
