"""Version 4: current M6.5 documentation baseline alignment.

Adds prescription persistence, canonical container validity, pickup evidence,
structured medication-impact alert fields, and schedule-to-prescription linkage.
"""

import sqlite3

VERSION = 4
NAME = "m65_current_baseline"

STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE prescription (
        prescription_id INTEGER PRIMARY KEY,
        patient_id INTEGER NOT NULL REFERENCES patient(patient_id) ON DELETE RESTRICT,
        medication_id INTEGER NOT NULL REFERENCES medication(medication_id) ON DELETE RESTRICT,
        dose_quantity INTEGER NOT NULL CHECK (dose_quantity > 0),
        frequency TEXT NOT NULL,
        instructions TEXT,
        start_date TEXT NOT NULL,
        timezone TEXT NOT NULL,
        end_date TEXT,
        safety_policy TEXT,
        active INTEGER NOT NULL CHECK (active IN (0,1))
    )
    """,
    "ALTER TABLE medication ADD COLUMN form TEXT",
    (
        "ALTER TABLE schedule ADD COLUMN prescription_id INTEGER "
        "REFERENCES prescription(prescription_id) ON DELETE SET NULL"
    ),
    "ALTER TABLE container ADD COLUMN content_validity TEXT NOT NULL DEFAULT 'UNKNOWN'",
    (
        "ALTER TABLE pickup_event ADD COLUMN evidence_source TEXT NOT NULL "
        "DEFAULT 'CAREGIVER_ASSERTED'"
    ),
    "ALTER TABLE pickup_event ADD COLUMN actor_id TEXT NOT NULL DEFAULT 'system'",
    "ALTER TABLE pickup_event ADD COLUMN actor_role TEXT NOT NULL DEFAULT 'SYSTEM'",
    "ALTER TABLE alert ADD COLUMN related_event_key TEXT",
    "ALTER TABLE alert ADD COLUMN impact TEXT",
    "ALTER TABLE alert ADD COLUMN reason TEXT",
    "ALTER TABLE alert ADD COLUMN device_action TEXT",
    "ALTER TABLE alert ADD COLUMN user_action TEXT",
    "ALTER TABLE alert ADD COLUMN recovery_target TEXT",
    "CREATE INDEX idx_prescription_patient ON prescription(patient_id)",
    "CREATE INDEX idx_prescription_medication ON prescription(medication_id)",
    "CREATE INDEX idx_schedule_prescription ON schedule(prescription_id)",
)


def apply(connection: sqlite3.Connection) -> None:
    for statement in STATEMENTS:
        connection.execute(statement)
