from datetime import UTC, date, datetime, time
from pathlib import Path

from medicine_dispenser.domain.enums import (
    BasePosition,
    ContainerPlacementTrust,
    DispenseGroupingMode,
    IdentityProvenance,
    InspectionAuthorizationSource,
    InspectionOutcome,
)
from medicine_dispenser.domain.models import (
    ActorContext,
    CarrierSlot,
    Container,
    ContainerPlacement,
    DispenseGroupingDecision,
    InspectionEvent,
    Medication,
    Patient,
    Schedule,
)
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def test_grouping_actor_and_placement_provenance_round_trip(tmp_path: Path) -> None:
    database = Database(tmp_path / "db.sqlite")
    assert database.initialize() >= 7
    occurred = datetime(2026, 8, 25, 10, 0, tzinfo=UTC)

    with SqliteUnitOfWork(database) as uow:
        uow.patients.save(Patient(1, "Patient", "UTC"))
        uow.medications.save(Medication(1, "Med"))
        uow.schedules.save(Schedule(1, 1, 1, 1, time(8), "DAILY", date(2026, 8, 25), "UTC"))
        uow.grouping_decisions.save(
            DispenseGroupingDecision(
                1,
                1,
                (1,),
                "morning",
                DispenseGroupingMode.TOGETHER,
                date(2026, 8, 25),
            )
        )
        uow.containers.save(Container("C-9"))
        uow.placements.save(
            ContainerPlacement(
                "C-9",
                CarrierSlot(4),
                trust=ContainerPlacementTrust.SENSED,
                identity_provenance=IdentityProvenance.SENSED,
            )
        )
        uow.events.save_inspection(
            InspectionEvent(
                1,
                "C-9",
                BasePosition.L,
                InspectionOutcome.MATCH,
                occurred,
                authorization_source=InspectionAuthorizationSource.HUMAN_CONFIRMED,
                identity_provenance=IdentityProvenance.SENSED,
                actor=ActorContext("caregiver-local", "CAREGIVER"),
            )
        )
        uow.commit()

    with SqliteUnitOfWork(database) as uow:
        assert uow.grouping_decisions.get(1) is not None
        placement = uow.placements.get_for_container("C-9")
        assert placement is not None
        assert placement.carrier_slot.index == 4
        assert placement.trust is ContainerPlacementTrust.SENSED
        inspection = uow.events.list_inspections()[0]
        assert inspection.authorization_source is InspectionAuthorizationSource.HUMAN_CONFIRMED
        assert inspection.actor.role == "CAREGIVER"
