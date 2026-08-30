"""M6.6 API integration coverage for preparation planning."""

from datetime import date, time
from pathlib import Path

from fastapi.testclient import TestClient

from medicine_dispenser.api import create_app
from medicine_dispenser.application import MedicineDispenserService
from medicine_dispenser.application.medication_plan_workflow import MedicationPlanWorkflow
from medicine_dispenser.application.preparation_planning import PreparationPlanningService
from medicine_dispenser.config.settings import Settings
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def _client(tmp_path: Path) -> TestClient:
    database_path = tmp_path / "m66-api.db"
    database = Database(database_path)
    assert database.initialize() == 11

    def factory() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(database)

    service = MedicineDispenserService(factory)
    service.create_patient(
        patient_id=1,
        display_name="Test patient",
        timezone="UTC",
        active=True,
    )
    MedicationPlanWorkflow(factory).create(
        patient_id=1,
        name="Vitamin D3",
        strength="1000 IU",
        form="TABLET",
        description=None,
        dose_quantity=1,
        frequency="THREE_TIMES_DAILY",
        instructions="Take as directed",
        recurrence_rule="DAILY",
        strength_value=1000,
        strength_unit="IU",
        manufacturer=None,
        meal_relationship="AFTER_MEAL",
        duration_type="LIFETIME",
        course_quantity=None,
        times_of_day=(time(6, 30), time(12, 30), time(18, 30)),
        start_date=date(2026, 8, 27),
        timezone="UTC",
        end_date=None,
        safety_policy=None,
        grouping=(),
    )
    settings = Settings.model_validate(
        {
            "environment": "test",
            "database_path": database_path,
            "simulation_mode": True,
        }
    )
    return TestClient(
        create_app(
            service=service,
            settings=settings,
            preparation_planning=PreparationPlanningService(factory),
        )
    )


def test_m66_calendar_slots_detail_and_assignment_api(tmp_path: Path) -> None:
    client = _client(tmp_path)

    calendar = client.get("/api/preparation/calendar/2027/11")
    assert calendar.status_code == 200
    assert calendar.json()["dates"][0] == "2027-11-01"
    assert calendar.json()["dates"][-1] == "2027-11-30"

    slots_response = client.get("/api/preparation/dates/2026-11-04/time-slots")
    assert slots_response.status_code == 200
    slots = slots_response.json()
    assert [item["meal_context"] for item in slots] == [
        "After breakfast",
        "After lunch",
        "After dinner",
    ]

    selected = slots[1]
    event_key = selected["event_key"]
    detail_response = client.get("/api/preparation/detail", params={"event_key": event_key})
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert len(detail["containers"]) == 12
    assert all(item["state"] == "UNASSIGNED" for item in detail["containers"])
    assert all(item["base_position"] is None for item in detail["containers"])

    save_response = client.put(
        "/api/preparation/plan",
        json={
            "event_key": event_key,
            "items": [
                {
                    "medication_id": selected["items"][0]["medication_id"],
                    "quantity": 2,
                }
            ],
            "container_id": "C-12",
            "actor_id": "caregiver-api-test",
            "actor_role": "CAREGIVER",
        },
    )
    assert save_response.status_code == 200
    assert save_response.json()["assigned"] is True
    assert save_response.json()["container_id"] == "C-12"

    refreshed = client.get("/api/preparation/detail", params={"event_key": event_key}).json()
    c12 = next(item for item in refreshed["containers"] if item["container_id"] == "C-12")
    assert c12["state"] == "ASSIGNED"
    assert c12["base_position"] is None
    assert refreshed["event"]["items"][0]["quantity"] == 2
