"""Tests for core M1 domain models and independent state machines."""

from datetime import UTC, date, datetime, time

import pytest

from medicine_dispenser.domain.enums import CompartmentLifecycle, ScheduledDoseState
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models import RemovableCompartment, Schedule, ScheduledDose


def test_registered_compartment_ids_are_not_limited_to_twelve() -> None:
    compartment = RemovableCompartment("c-25")

    assert compartment.c_id == "C-25"


def test_schedule_validates_timezone_and_date_range() -> None:
    schedule = Schedule(
        schedule_id=1,
        patient_id=1,
        medication_id=1,
        quantity=2,
        time_of_day=time(8, 30),
        recurrence_rule="DAILY",
        start_date=date(2026, 8, 17),
        end_date=date(2026, 8, 31),
        timezone="Asia/Jakarta",
    )

    assert schedule.timezone == "Asia/Jakarta"

    with pytest.raises(DomainValidationError, match="end_date"):
        Schedule(
            schedule_id=2,
            patient_id=1,
            medication_id=1,
            quantity=1,
            time_of_day=time(8),
            recurrence_rule="DAILY",
            start_date=date(2026, 8, 17),
            end_date=date(2026, 8, 16),
            timezone="Asia/Jakarta",
        )


def test_scheduled_dose_requires_timezone_aware_due_time() -> None:
    with pytest.raises(DomainValidationError, match="timezone-aware"):
        ScheduledDose(
            scheduled_dose_id=1,
            schedule_id=1,
            due_at=datetime(2026, 8, 17, 8, 30),
        )


def test_dose_and_compartment_states_remain_independent() -> None:
    compartment = RemovableCompartment("C-1", lifecycle=CompartmentLifecycle.PRESENTED)
    dose = ScheduledDose(
        scheduled_dose_id=1,
        schedule_id=1,
        due_at=datetime(2026, 8, 17, 8, 30, tzinfo=UTC),
        state=ScheduledDoseState.NOT_COLLECTED,
    )

    assert compartment.lifecycle is CompartmentLifecycle.PRESENTED
    assert dose.state is ScheduledDoseState.NOT_COLLECTED
