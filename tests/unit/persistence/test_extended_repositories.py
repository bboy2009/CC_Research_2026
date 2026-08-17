"""Round-trip tests for dose assignment, compartment content, events, and alerts."""

from datetime import UTC, date, datetime, time
from pathlib import Path

from medicine_dispenser.domain.enums import AlertSeverity, InspectionOutcome, PickupOutcome, Station
from medicine_dispenser.domain.models import (
    Alert,
    CompartmentMedication,
    DoseAssignment,
    InspectionEvent,
    Medication,
    Patient,
    PickupEvent,
    PresentationEvent,
    RemovableCompartment,
    Schedule,
    ScheduledDose,
    SystemEvent,
)
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def test_extended_repositories_round_trip(tmp_path: Path) -> None:
    database = Database(tmp_path / "medicine_dispenser.db")
    database.initialize()
    occurred_at = datetime(2026, 8, 17, 8, 30, tzinfo=UTC)

    dose = ScheduledDose(1, 1, occurred_at)
    assignment = DoseAssignment(1, 1, "C-1")
    content = CompartmentMedication("C-1", 1, 2)
    inspection = InspectionEvent(
        1,
        "C-1",
        Station.A,
        InspectionOutcome.MATCH,
        occurred_at,
        scheduled_dose_id=1,
        evidence_reference="inspection/1.jpg",
    )
    presentation = PresentationEvent(1, 1, "C-1", occurred_at)
    pickup = PickupEvent(1, 1, "C-1", PickupOutcome.COLLECTED, occurred_at)
    alert = Alert(1, "TEST_ALERT", AlertSeverity.WARNING, "Test alert", occurred_at)
    system_event = SystemEvent(1, "TEST_EVENT", occurred_at, {"source": "pytest"})

    with SqliteUnitOfWork(database) as uow:
        uow.patients.save(Patient(1, "Patient One", "UTC"))
        uow.medications.save(Medication(1, "Medication A"))
        uow.schedules.save(
            Schedule(
                1,
                1,
                1,
                2,
                time(8, 30),
                "DAILY",
                date(2026, 8, 17),
                "UTC",
            )
        )
        uow.compartments.save(RemovableCompartment("C-1"))
        uow.scheduled_doses.save(dose)
        uow.dose_assignments.save(assignment)
        uow.compartment_medications.save(content)
        uow.events.save_inspection(inspection)
        uow.events.save_presentation(presentation)
        uow.events.save_pickup(pickup)
        uow.events.save_alert(alert)
        uow.events.save_system_event(system_event)
        uow.commit()

    with SqliteUnitOfWork(database) as uow:
        assert uow.scheduled_doses.get(1) == dose
        assert uow.dose_assignments.get_for_dose(1) == assignment
        assert uow.compartment_medications.list_for_compartment("C-1") == (content,)
        assert uow.events.list_inspections() == (inspection,)
        assert uow.events.list_presentations() == (presentation,)
        assert uow.events.list_pickups() == (pickup,)
        assert uow.events.list_alerts() == (alert,)
        assert uow.events.list_system_events() == (system_event,)
