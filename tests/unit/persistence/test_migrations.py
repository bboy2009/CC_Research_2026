"""Tests for deterministic, versioned SQLite schema initialization."""

from pathlib import Path

from medicine_dispenser.persistence import Database

EXPECTED_TABLES = {
    "alert",
    "carousel_state",
    "compartment_medication",
    "compartment_placement",
    "dose_assignment",
    "inspection_event",
    "medication",
    "patient",
    "pickup_event",
    "presentation_event",
    "removable_compartment",
    "schedule",
    "scheduled_dose",
    "schema_version",
    "system_event",
}


def test_fresh_database_migrates_to_version_one(tmp_path: Path) -> None:
    database = Database(tmp_path / "medicine_dispenser.db")

    assert database.schema_version() == 0
    assert database.initialize() == 1
    assert database.schema_version() == 1

    connection = database.connect()
    try:
        tables = {
            str(row["name"])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
    finally:
        connection.close()

    assert EXPECTED_TABLES <= tables


def test_migrations_are_idempotent_and_foreign_keys_are_enabled(tmp_path: Path) -> None:
    database = Database(tmp_path / "medicine_dispenser.db")

    assert database.initialize() == 1
    assert database.initialize() == 1

    connection = database.connect()
    try:
        foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()
        versions = connection.execute(
            "SELECT version FROM schema_version ORDER BY version"
        ).fetchall()
    finally:
        connection.close()

    assert foreign_keys is not None
    assert int(foreign_keys[0]) == 1
    assert [int(row["version"]) for row in versions] == [1]
