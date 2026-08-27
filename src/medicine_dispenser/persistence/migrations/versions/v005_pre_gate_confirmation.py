"""Version 5: persisted pre-gate human dispense confirmation."""

import sqlite3

VERSION = 5
NAME = "pre_gate_confirmation"

STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE pre_gate_dispense_confirmation (
        confirmation_id INTEGER PRIMARY KEY,
        event_key TEXT NOT NULL,
        scheduled_dose_ids TEXT NOT NULL,
        container_id TEXT NOT NULL REFERENCES container(container_id) ON DELETE RESTRICT,
        requested_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        state TEXT NOT NULL CHECK (
            state IN ('PENDING','CONFIRMED','REJECTED','TIMED_OUT','ABORTED')
        ),
        actor_id TEXT NOT NULL DEFAULT 'system',
        actor_role TEXT NOT NULL DEFAULT 'SYSTEM',
        decided_at TEXT,
        evidence_reference TEXT
    )
    """,
    (
        "CREATE INDEX idx_pre_gate_confirmation_event "
        "ON pre_gate_dispense_confirmation(event_key, state)"
    ),
    (
        "CREATE INDEX idx_pre_gate_confirmation_container "
        "ON pre_gate_dispense_confirmation(container_id, state)"
    ),
)


def apply(connection: sqlite3.Connection) -> None:
    for statement in STATEMENTS:
        connection.execute(statement)
