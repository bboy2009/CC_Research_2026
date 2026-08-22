"""Integration tests for the initial FastAPI/SQLite vertical slice."""

from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from medicine_dispenser.api import create_app
from medicine_dispenser.application import MedicineDispenserService
from medicine_dispenser.config.settings import Settings
from medicine_dispenser.domain.models import (
    CarouselPose,
    CarrierPosition,
    CompartmentPlacement,
    DoseAssignment,
    RemovableCompartment,
    ScheduledDose,
)
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def _client(tmp_path: Path) -> tuple[TestClient, Database]:
    database_path = tmp_path / "api.db"
    database = Database(database_path)
    database.initialize()
    service = MedicineDispenserService(lambda: SqliteUnitOfWork(database))
    settings = Settings.model_validate(
        {
            "environment": "test",
            "database_path": database_path,
            "simulation_mode": True,
        }
    )
    return TestClient(create_app(service=service, settings=settings)), database


def test_health_and_empty_carousel(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)

    assert client.get("/api/health").json() == {"status": "ok"}

    carousel = client.get("/api/carousel")
    assert carousel.status_code == 200
    payload = carousel.json()
    assert payload["position_at_slot_l"] == 1
    assert payload["position_at_station_a"] == 2
    assert payload["installed_count"] == 0
    assert len(payload["positions"]) == 12
    assert payload["positions"][0]["station"] == "L"


def test_patient_medication_and_schedule_api(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)

    patient = client.post(
        "/api/patients",
        json={
            "patient_id": 1,
            "display_name": "Test Patient",
            "timezone": "Asia/Jakarta",
        },
    )
    assert patient.status_code == 201

    medication = client.post(
        "/api/medications",
        json={
            "medication_id": 10,
            "name": "Example Medicine",
            "strength": "10 mg",
        },
    )
    assert medication.status_code == 201

    schedule = client.post(
        "/api/schedules",
        json={
            "schedule_id": 100,
            "patient_id": 1,
            "medication_id": 10,
            "quantity": 1,
            "time_of_day": "08:00:00",
            "recurrence_rule": "DAILY",
            "start_date": "2026-08-17",
            "timezone": "Asia/Jakarta",
        },
    )
    assert schedule.status_code == 201
    assert schedule.json()["medication_id"] == 10
    assert len(client.get("/api/schedules").json()) == 1


def test_carousel_and_next_dose_are_backed_by_sqlite(tmp_path: Path) -> None:
    client, database = _client(tmp_path)

    patient = client.post(
        "/api/patients",
        json={
            "patient_id": 1,
            "display_name": "Test Patient",
            "timezone": "Asia/Jakarta",
        },
    )
    assert patient.status_code == 201
    medication = client.post(
        "/api/medications",
        json={"medication_id": 10, "name": "Example Medicine"},
    )
    assert medication.status_code == 201
    schedule = client.post(
        "/api/schedules",
        json={
            "schedule_id": 100,
            "patient_id": 1,
            "medication_id": 10,
            "quantity": 1,
            "time_of_day": "08:00:00",
            "recurrence_rule": "DAILY",
            "start_date": "2026-08-17",
            "timezone": "Asia/Jakarta",
        },
    )
    assert schedule.status_code == 201

    with SqliteUnitOfWork(database) as uow:
        uow.compartments.save(RemovableCompartment("C-42"))
        uow.placements.save(CompartmentPlacement("C-42", CarrierPosition(7)))
        uow.carousel.save(CarouselPose(CarrierPosition(7)))
        uow.scheduled_doses.save(
            ScheduledDose(
                scheduled_dose_id=1000,
                schedule_id=100,
                due_at=datetime(2026, 8, 18, 1, 0, tzinfo=UTC),
            )
        )
        uow.dose_assignments.save(
            DoseAssignment(
                assignment_id=2000,
                scheduled_dose_id=1000,
                compartment_id="C-42",
            )
        )
        uow.commit()

    carousel = client.get("/api/carousel").json()
    assert carousel["position_at_slot_l"] == 7
    assert carousel["position_at_station_a"] == 8
    assert carousel["installed_count"] == 1
    position_seven = next(item for item in carousel["positions"] if item["position"] == 7)
    assert position_seven["station"] == "L"
    assert position_seven["compartment_id"] == "C-42"

    next_dose = client.get("/api/next-dose")
    assert next_dose.status_code == 200
    assert next_dose.json()["dose"]["scheduled_dose_id"] == 1000
    assert next_dose.json()["compartment_id"] == "C-42"
