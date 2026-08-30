"""Tests for deterministic, versioned SQLite schema initialization."""

import sqlite3
from pathlib import Path

from medicine_dispenser.persistence import Database
from medicine_dispenser.persistence.migrations.versions import (
    v008_provenance_default_correction,
)

EXPECTED_TABLES = {
    "alert",
    "carousel_state",
    "container",
    "container_medication",
    "container_placement",
    "container_preparation_item",
    "container_preparation_plan",
    "dispense_grouping_decision",
    "dispense_grouping_member",
    "dose_assignment",
    "inspection_event",
    "medication",
    "patient",
    "pickup_event",
    "presentation_event",
    "schedule",
    "scheduled_dose",
    "schema_version",
    "system_event",
}


def test_fresh_database_migrates_to_version_four(tmp_path: Path) -> None:
    database = Database(tmp_path / "medicine_dispenser.db")

    assert database.schema_version() == 0
    assert database.initialize() >= 7
    assert database.schema_version() >= 7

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

    assert database.initialize() >= 7
    assert database.initialize() >= 7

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
    assert [int(row["version"]) for row in versions] == list(
        range(1, database.schema_version() + 1)
    )


def test_v008_preserves_placement_supported_by_post_v003_inspection() -> None:
    """v008 must not downgrade a placement legitimately established after v003."""

    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript(
            """
            CREATE TABLE schema_version (
                version INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                applied_at TEXT NOT NULL
            );
            INSERT INTO schema_version(version, name, applied_at)
            VALUES (3, 'architecture_alignment', '2026-08-26T10:00:00+00:00');

            CREATE TABLE inspection_event (
                inspection_event_id INTEGER PRIMARY KEY,
                container_id TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                authorization_source TEXT NOT NULL,
                identity_provenance TEXT NOT NULL,
                actor_id TEXT NOT NULL,
                actor_role TEXT NOT NULL
            );

            CREATE TABLE container_placement (
                container_id TEXT PRIMARY KEY,
                trust_state TEXT NOT NULL,
                identity_provenance TEXT NOT NULL
            );

            INSERT INTO container_placement(container_id, trust_state, identity_provenance)
            VALUES
                ('C-old', 'ASSERTED', 'ASSERTED'),
                ('C-new', 'ASSERTED', 'ASSERTED');

            INSERT INTO inspection_event(
                inspection_event_id, container_id, occurred_at,
                authorization_source, identity_provenance, actor_id, actor_role
            ) VALUES (
                1, 'C-new', '2026-08-26T11:00:00+00:00',
                'HUMAN_CONFIRMED', 'ASSERTED', 'caregiver-1', 'CAREGIVER'
            );
            """
        )

        v008_provenance_default_correction.apply(connection)

        rows = {
            row[0]: (row[1], row[2])
            for row in connection.execute(
                "SELECT container_id, trust_state, identity_provenance FROM container_placement"
            )
        }
        assert rows["C-old"] == ("UNTRUSTED", "UNKNOWN")
        assert rows["C-new"] == ("ASSERTED", "ASSERTED")
    finally:
        connection.close()


def test_v011_deactivates_older_overlapping_grouping_decisions() -> None:
    from medicine_dispenser.persistence.migrations.versions import (
        v011_grouping_conflict_repair,
    )

    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    try:
        connection.executescript(
            """
            CREATE TABLE dispense_grouping_decision (
                grouping_decision_id INTEGER PRIMARY KEY,
                patient_id INTEGER NOT NULL,
                grouping_key TEXT NOT NULL,
                mode TEXT NOT NULL,
                effective_from TEXT NOT NULL,
                active INTEGER NOT NULL
            );
            CREATE TABLE dispense_grouping_member (
                grouping_decision_id INTEGER NOT NULL,
                schedule_id INTEGER NOT NULL,
                PRIMARY KEY (grouping_decision_id, schedule_id)
            );

            INSERT INTO dispense_grouping_decision VALUES
                (1, 1, 'old', 'TOGETHER', '2026-08-30', 1),
                (2, 1, 'new', 'TOGETHER', '2026-08-30', 1),
                (3, 1, 'unrelated', 'SEPARATE', '2026-08-30', 1);

            INSERT INTO dispense_grouping_member VALUES
                (1, 1),
                (1, 2),
                (2, 1),
                (2, 2),
                (2, 3),
                (3, 4);
            """
        )

        v011_grouping_conflict_repair.apply(connection)

        rows = connection.execute(
            "SELECT grouping_decision_id, active FROM dispense_grouping_decision "
            "ORDER BY grouping_decision_id"
        ).fetchall()
        states = {int(row["grouping_decision_id"]): bool(row["active"]) for row in rows}
        assert states == {1: False, 2: True, 3: True}
    finally:
        connection.close()
