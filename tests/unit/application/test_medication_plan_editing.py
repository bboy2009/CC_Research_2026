from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import TypedDict

import pytest

from medicine_dispenser.application.errors import ApplicationValidationError
from medicine_dispenser.application.medication_plan_workflow import (
    GroupingSelection,
    MedicationPlanWorkflow,
)
from medicine_dispenser.application.service import (
    MedicineDispenserService,
    UnitOfWorkFactory,
)
from medicine_dispenser.domain.enums import (
    ContainerContentValidity,
    ContainerLifecycle,
    DispenseGroupingMode,
    ScheduledDoseState,
    StorageAcceptanceOutcome,
)
from medicine_dispenser.domain.models import Container, DoseAssignment, ScheduledDose
from medicine_dispenser.persistence.database import Database
from medicine_dispenser.persistence.unit_of_work import SqliteUnitOfWork


class MedicationPlanCreatePayload(TypedDict):
    patient_id: int
    name: str
    strength: str | None
    form: str | None
    description: str | None
    dose_quantity: int
    frequency: str
    instructions: str | None
    recurrence_rule: str
    strength_value: int | None
    strength_unit: str | None
    manufacturer: str | None
    meal_relationship: str
    duration_type: str
    course_quantity: int | None
    times_of_day: tuple[time, ...]
    start_date: date
    timezone: str
    end_date: date | None
    safety_policy: str | None
    grouping: tuple[GroupingSelection, ...]


def _factory(tmp_path: Path) -> UnitOfWorkFactory:
    database = Database(tmp_path / "medication-plan.db")
    assert database.initialize() == 11

    def factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    MedicineDispenserService(factory).create_patient(
        patient_id=1,
        display_name="Test patient",
        timezone="UTC",
        active=True,
    )
    return factory


def _base_payload() -> MedicationPlanCreatePayload:
    return {
        "patient_id": 1,
        "name": "Ultimate Omega-3",
        "strength": "900 mg",
        "form": "CAPSULE",
        "description": None,
        "dose_quantity": 1,
        "frequency": "THREE_TIMES_DAILY",
        "instructions": None,
        "recurrence_rule": "DAILY",
        "strength_value": 900,
        "strength_unit": "mg",
        "manufacturer": "Nordic Naturals",
        "meal_relationship": "NONE",
        "duration_type": "LIFETIME",
        "course_quantity": None,
        "times_of_day": (time(6), time(12), time(18)),
        "start_date": date(2026, 8, 27),
        "timezone": "UTC",
        "end_date": None,
        "safety_policy": None,
        "grouping": (),
    }


def test_prn_plan_persists_manufacturer_without_schedules(tmp_path: Path) -> None:
    factory = _factory(tmp_path)
    workflow = MedicationPlanWorkflow(factory)
    payload = _base_payload()
    payload["frequency"] = "AS_NEEDED"
    payload["recurrence_rule"] = "PRN"
    payload["times_of_day"] = ()

    result = workflow.create(**payload)

    assert result.schedule_ids == ()
    service = MedicineDispenserService(factory)
    medication = service.list_medications()[0]
    prescription = service.list_prescriptions()[0]
    assert medication.manufacturer == "Nordic Naturals"
    assert medication.strength_value == 900
    assert medication.strength_unit == "mg"
    assert prescription.frequency == "AS_NEEDED"
    assert prescription.duration_type == "LIFETIME"


def test_frequency_requires_exact_number_of_times(tmp_path: Path) -> None:
    workflow = MedicationPlanWorkflow(_factory(tmp_path))
    payload = _base_payload()
    payload["times_of_day"] = (time(8),)

    with pytest.raises(ApplicationValidationError, match="exactly 3"):
        workflow.create(**payload)


def test_edit_releases_assignment_and_marks_container_for_reprepare(tmp_path: Path) -> None:
    factory = _factory(tmp_path)
    workflow = MedicationPlanWorkflow(factory)
    original = workflow.create(**_base_payload())

    with factory() as uow:
        container = Container(
            "C-1",
            lifecycle=ContainerLifecycle.LOADED,
            content_validity=ContainerContentValidity.MATCHED,
            storage_outcome=StorageAcceptanceOutcome.ACCEPTED_ASSIGNED,
        )
        uow.containers.save(container)
        dose = ScheduledDose(
            scheduled_dose_id=1,
            schedule_id=original.schedule_ids[0],
            due_at=datetime.now(UTC) + timedelta(days=1),
            state=ScheduledDoseState.SCHEDULED,
        )
        uow.scheduled_doses.save(dose)
        uow.dose_assignments.save(
            DoseAssignment(
                assignment_id=1,
                scheduled_dose_id=dose.scheduled_dose_id,
                container_id=container.container_id,
            )
        )
        uow.commit()

    updated_payload = _base_payload()
    updated_payload["frequency"] = "TWICE_DAILY"
    updated_payload["times_of_day"] = (time(6), time(18))
    impact = workflow.preview_update(original.prescription_id, **updated_payload)
    assert impact.affected_future_dose_count == 1
    assert impact.affected_container_ids == ("C-1",)
    assert impact.requires_repreparation is True

    result = workflow.update(original.prescription_id, **updated_payload)
    assert len(result.schedule_ids) == 2
    assert result.impact is not None and result.impact.requires_repreparation

    with factory() as uow:
        stored_dose = uow.scheduled_doses.get(1)
        stored_container = uow.containers.get("C-1")
        assert stored_dose is not None
        assert stored_dose.state is ScheduledDoseState.CANCELLED
        assert uow.dose_assignments.get_for_dose(1) is None
        assert stored_container is not None
        assert stored_container.content_validity is ContainerContentValidity.MISMATCHED
        assert stored_container.storage_outcome is StorageAcceptanceOutcome.ACCEPTED_UNASSIGNED
        assert stored_container.storage_reason == "PRESCRIPTION_CHANGED_REPREPARE_REQUIRED"


def test_new_grouping_choice_supersedes_overlapping_active_decision(tmp_path: Path) -> None:
    factory = _factory(tmp_path)
    workflow = MedicationPlanWorkflow(factory)

    first_payload = _base_payload()
    first_payload["name"] = "Medication A"
    first_payload["frequency"] = "ONCE_DAILY"
    first_payload["times_of_day"] = (time(8),)
    first = workflow.create(**first_payload)

    second_payload = _base_payload()
    second_payload["name"] = "Medication B"
    second_payload["frequency"] = "ONCE_DAILY"
    second_payload["times_of_day"] = (time(8),)
    second_payload["grouping"] = (
        GroupingSelection(
            time_of_day=time(8),
            existing_schedule_ids=(first.schedule_ids[0],),
            mode=DispenseGroupingMode.TOGETHER,
        ),
    )
    second = workflow.create(**second_payload)

    third_payload = _base_payload()
    third_payload["name"] = "Medication C"
    third_payload["frequency"] = "ONCE_DAILY"
    third_payload["times_of_day"] = (time(8),)
    third_payload["grouping"] = (
        GroupingSelection(
            time_of_day=time(8),
            existing_schedule_ids=(first.schedule_ids[0], second.schedule_ids[0]),
            mode=DispenseGroupingMode.TOGETHER,
        ),
    )
    third = workflow.create(**third_payload)

    with factory() as uow:
        decisions = uow.grouping_decisions.list_all()

    assert len(decisions) == 2
    assert decisions[0].active is False
    assert decisions[1].active is True
    assert decisions[1].schedule_ids == tuple(
        sorted((first.schedule_ids[0], second.schedule_ids[0], third.schedule_ids[0]))
    )
