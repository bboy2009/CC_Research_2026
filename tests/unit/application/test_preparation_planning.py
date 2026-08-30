from datetime import date, time
from pathlib import Path

from medicine_dispenser.application.medication_plan_workflow import MedicationPlanWorkflow
from medicine_dispenser.application.preparation_planning import PreparationPlanningService
from medicine_dispenser.application.service import MedicineDispenserService, UnitOfWorkFactory
from medicine_dispenser.domain.models import CarouselPose, CarrierSlot, ContainerPlacement
from medicine_dispenser.persistence.database import Database
from medicine_dispenser.persistence.unit_of_work import SqliteUnitOfWork


def _factory(tmp_path: Path) -> UnitOfWorkFactory:
    database = Database(tmp_path / "preparation.db")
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


def _create_lifetime_plan(factory: UnitOfWorkFactory) -> None:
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


def test_lifetime_calendar_projection_is_not_fixed_to_ninety_days(tmp_path: Path) -> None:
    factory = _factory(tmp_path)
    _create_lifetime_plan(factory)
    service = PreparationPlanningService(factory)

    dates = service.month_has_events(year=2027, month=11)

    assert dates[0] == date(2027, 11, 1)
    assert dates[-1] == date(2027, 11, 30)
    assert len(dates) == 30


def test_time_slots_include_medicine_names_and_meal_context(tmp_path: Path) -> None:
    factory = _factory(tmp_path)
    _create_lifetime_plan(factory)
    service = PreparationPlanningService(factory)

    slots = service.time_slots(date(2026, 11, 4))

    assert len(slots) == 3
    assert [slot.meal_context for slot in slots] == [
        "After breakfast",
        "After lunch",
        "After dinner",
    ]
    assert all(slot.items[0].medication_name == "Vitamin D3" for slot in slots)


def test_preparation_assignment_and_inserted_state_are_derived_separately(
    tmp_path: Path,
) -> None:
    factory = _factory(tmp_path)
    _create_lifetime_plan(factory)
    service = PreparationPlanningService(factory)
    event = service.time_slots(date(2026, 11, 4))[1]

    initial = service.detail(event.event_key)
    assert len(initial.containers) == 12
    assert all(item.state == "UNASSIGNED" for item in initial.containers)
    assert all(item.base_position is None for item in initial.containers)

    result = service.save(
        event_key=event.event_key,
        items=((event.items[0].medication_id, 2),),
        container_id="C-12",
        actor_id="caregiver-test",
        actor_role="CAREGIVER",
    )
    assert result.assigned is True

    assigned = service.detail(event.event_key)
    c12 = next(item for item in assigned.containers if item.container_id == "C-12")
    assert c12.state == "ASSIGNED"
    assert c12.base_position is None
    assert c12.preparation_due_at == event.due_at
    assert c12.medication_names == ("Vitamin D3",)
    assert assigned.event.items[0].quantity == 2

    with factory() as uow:
        saved_events = tuple(
            event
            for event in uow.events.list_system_events()
            if event.event_type == "PREPARATION_PLAN_SAVED"
        )
        assert len(saved_events) == 1
        assert saved_events[0].actor.actor_id == "caregiver-test"
        assert saved_events[0].details["container_id"] == "C-12"
        assert saved_events[0].details["items"].endswith(":2")

    with factory() as uow:
        uow.carousel.save(CarouselPose(CarrierSlot(1)))
        uow.placements.save(ContainerPlacement(container_id="C-12", carrier_slot=CarrierSlot(4)))
        uow.commit()

    inserted = service.detail(event.event_key)
    c12 = next(item for item in inserted.containers if item.container_id == "C-12")
    assert c12.state == "ASSIGNED_INSERTED"
    assert c12.base_position is not None
