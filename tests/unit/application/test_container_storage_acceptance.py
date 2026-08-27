from datetime import UTC, datetime, timedelta

from medicine_dispenser.application.container_storage_acceptance import select_storage_target
from medicine_dispenser.domain.enums import StorageAcceptanceOutcome, StorageMatchMode
from medicine_dispenser.domain.models import DeviceDispenseEvent, DispenseItem


def _event(key: str, due_at: datetime, medication_id: int = 1) -> DeviceDispenseEvent:
    return DeviceDispenseEvent(key, due_at, (1,), (DispenseItem(medication_id, 1),))


def test_automatic_matching_uses_inclusive_48_hour_horizon() -> None:
    inspected = datetime(2026, 8, 25, 10, 0, tzinfo=UTC)
    target = _event("E48", inspected + timedelta(hours=48))

    result = select_storage_target(
        inspected_at=inspected,
        observed_items=(DispenseItem(1, 1),),
        future_events=(target,),
        mode=StorageMatchMode.AUTOMATIC,
    )

    assert result.outcome is StorageAcceptanceOutcome.ACCEPTED_ASSIGNED
    assert result.matched_event_key == "E48"


def test_automatic_matching_uses_event_key_as_same_instant_tie_break() -> None:
    inspected = datetime(2026, 8, 25, 10, 0, tzinfo=UTC)
    due = inspected + timedelta(hours=4)
    later_key_first = _event("B", due)
    earlier_key = _event("A", due)

    result = select_storage_target(
        inspected_at=inspected,
        observed_items=(DispenseItem(1, 1),),
        future_events=(later_key_first, earlier_key),
        mode=StorageMatchMode.AUTOMATIC,
    )

    assert result.matched_event_key == "A"


def test_manual_mode_never_silently_redirects_to_another_matching_event() -> None:
    inspected = datetime(2026, 8, 25, 10, 0, tzinfo=UTC)
    wrong = _event("wrong", inspected + timedelta(hours=2), medication_id=2)
    matching = _event("match", inspected + timedelta(hours=3), medication_id=1)

    result = select_storage_target(
        inspected_at=inspected,
        observed_items=(DispenseItem(1, 1),),
        future_events=(wrong, matching),
        mode=StorageMatchMode.MANUAL,
        manual_event_key="wrong",
    )

    assert result.outcome is StorageAcceptanceOutcome.REJECTED
    assert result.matched_event_key is None
