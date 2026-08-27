"""Version 3: architecture-review alignment for M6.5."""

import sqlite3

VERSION = 3
NAME = "architecture_alignment"

STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE dispense_grouping_decision (
        grouping_decision_id INTEGER PRIMARY KEY,
        patient_id INTEGER NOT NULL REFERENCES patient(patient_id) ON DELETE RESTRICT,
        grouping_key TEXT NOT NULL,
        mode TEXT NOT NULL CHECK (mode IN ('TOGETHER','SEPARATE')),
        effective_from TEXT NOT NULL,
        active INTEGER NOT NULL CHECK (active IN (0,1))
    )
    """,
    """
    CREATE TABLE dispense_grouping_member (
        grouping_decision_id INTEGER NOT NULL
            REFERENCES dispense_grouping_decision(grouping_decision_id) ON DELETE CASCADE,
        schedule_id INTEGER NOT NULL REFERENCES schedule(schedule_id) ON DELETE RESTRICT,
        PRIMARY KEY (grouping_decision_id, schedule_id)
    )
    """,
    "CREATE INDEX idx_grouping_member_schedule ON dispense_grouping_member(schedule_id)",
    (
        "ALTER TABLE inspection_event ADD COLUMN authorization_source "
        "TEXT NOT NULL DEFAULT 'HUMAN_CONFIRMED'"
    ),
    "ALTER TABLE inspection_event ADD COLUMN identity_provenance TEXT NOT NULL DEFAULT 'ASSERTED'",
    "ALTER TABLE inspection_event ADD COLUMN actor_id TEXT NOT NULL DEFAULT 'system'",
    "ALTER TABLE inspection_event ADD COLUMN actor_role TEXT NOT NULL DEFAULT 'SYSTEM'",
    "ALTER TABLE dose_assignment ADD COLUMN assignment_source TEXT NOT NULL DEFAULT 'NORMAL'",
    "ALTER TABLE dose_assignment ADD COLUMN actor_id TEXT NOT NULL DEFAULT 'system'",
    "ALTER TABLE dose_assignment ADD COLUMN actor_role TEXT NOT NULL DEFAULT 'SYSTEM'",
    "ALTER TABLE alert ADD COLUMN actor_id TEXT NOT NULL DEFAULT 'system'",
    "ALTER TABLE alert ADD COLUMN actor_role TEXT NOT NULL DEFAULT 'SYSTEM'",
    "ALTER TABLE system_event ADD COLUMN actor_id TEXT NOT NULL DEFAULT 'system'",
    "ALTER TABLE system_event ADD COLUMN actor_role TEXT NOT NULL DEFAULT 'SYSTEM'",
    "ALTER TABLE container_placement ADD COLUMN trust_state TEXT NOT NULL DEFAULT 'ASSERTED'",
    (
        "ALTER TABLE container_placement ADD COLUMN identity_provenance "
        "TEXT NOT NULL DEFAULT 'ASSERTED'"
    ),
)


def apply(connection: sqlite3.Connection) -> None:
    for statement in STATEMENTS:
        connection.execute(statement)
