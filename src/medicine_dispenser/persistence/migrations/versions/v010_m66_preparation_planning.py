"""Version 10: M6.6 preparation planning and container-selection persistence."""

import sqlite3

VERSION = 10
NAME = "m66_preparation_planning"

STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE container_preparation_plan (
        preparation_id INTEGER PRIMARY KEY,
        event_key TEXT NOT NULL UNIQUE,
        due_at TEXT NOT NULL,
        container_id TEXT REFERENCES container(container_id) ON DELETE RESTRICT,
        active INTEGER NOT NULL CHECK (active IN (0, 1))
    )
    """,
    """
    CREATE TABLE container_preparation_item (
        preparation_id INTEGER NOT NULL
            REFERENCES container_preparation_plan(preparation_id) ON DELETE CASCADE,
        medication_id INTEGER NOT NULL
            REFERENCES medication(medication_id) ON DELETE RESTRICT,
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        PRIMARY KEY (preparation_id, medication_id)
    )
    """,
    """
    CREATE INDEX ix_container_preparation_plan_container
    ON container_preparation_plan(container_id)
    """,
)


def apply(connection: sqlite3.Connection) -> None:
    for statement in STATEMENTS:
        connection.execute(statement)
