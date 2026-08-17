"""Transaction and placement-invariant tests for the SQLite Unit of Work."""

import sqlite3
from pathlib import Path

import pytest

from medicine_dispenser.domain.models import (
    CarrierPosition,
    CompartmentPlacement,
    Patient,
    RemovableCompartment,
)
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


def test_uncommitted_work_is_rolled_back_on_exception(tmp_path: Path) -> None:
    database = Database(tmp_path / "medicine_dispenser.db")
    database.initialize()

    with pytest.raises(RuntimeError, match="force rollback"):
        with SqliteUnitOfWork(database) as uow:
            uow.patients.save(Patient(1, "Temporary Patient", "UTC"))
            raise RuntimeError("force rollback")

    with SqliteUnitOfWork(database) as uow:
        assert uow.patients.get(1) is None


def test_database_enforces_unique_positions_and_maximum_eleven_placements(tmp_path: Path) -> None:
    database = Database(tmp_path / "medicine_dispenser.db")
    database.initialize()

    with SqliteUnitOfWork(database) as uow:
        for index in range(1, 13):
            uow.compartments.save(RemovableCompartment(f"C-{index}"))
        uow.commit()

    with SqliteUnitOfWork(database) as uow:
        for index in range(1, 12):
            uow.placements.save(CompartmentPlacement(f"C-{index}", CarrierPosition(index)))
        uow.commit()

    with pytest.raises(sqlite3.IntegrityError, match="maximum 11"):
        with SqliteUnitOfWork(database) as uow:
            uow.placements.save(CompartmentPlacement("C-12", CarrierPosition(12)))

    with SqliteUnitOfWork(database) as uow:
        assert len(uow.placements.list_all()) == 11

    with SqliteUnitOfWork(database) as uow:
        uow.placements.delete_for_compartment("C-11")
        uow.commit()

    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        with SqliteUnitOfWork(database) as uow:
            uow.placements.save(CompartmentPlacement("C-12", CarrierPosition(1)))


def test_unit_of_work_does_not_run_migrations_implicitly(tmp_path: Path) -> None:
    database = Database(tmp_path / "uninitialized.db")

    assert database.schema_version() == 0

    with pytest.raises(sqlite3.OperationalError, match="no such table"):
        with SqliteUnitOfWork(database) as uow:
            uow.patients.get(1)

    assert database.schema_version() == 0
