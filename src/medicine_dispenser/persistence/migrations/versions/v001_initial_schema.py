"""Version 1: initial Medicine Dispenser production persistence schema."""

import sqlite3

VERSION = 1
NAME = "initial_schema"

STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE patient (
        patient_id INTEGER PRIMARY KEY,
        display_name TEXT NOT NULL,
        timezone TEXT NOT NULL,
        active INTEGER NOT NULL CHECK (active IN (0, 1))
    )
    """,
    """
    CREATE TABLE medication (
        medication_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        strength TEXT,
        description TEXT,
        active INTEGER NOT NULL CHECK (active IN (0, 1))
    )
    """,
    """
    CREATE TABLE schedule (
        schedule_id INTEGER PRIMARY KEY,
        patient_id INTEGER NOT NULL REFERENCES patient(patient_id) ON DELETE RESTRICT,
        medication_id INTEGER NOT NULL REFERENCES medication(medication_id) ON DELETE RESTRICT,
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        time_of_day TEXT NOT NULL,
        recurrence_rule TEXT NOT NULL,
        start_date TEXT NOT NULL,
        timezone TEXT NOT NULL,
        end_date TEXT,
        active INTEGER NOT NULL CHECK (active IN (0, 1))
    )
    """,
    """
    CREATE TABLE removable_compartment (
        compartment_id TEXT PRIMARY KEY,
        lifecycle TEXT NOT NULL,
        active INTEGER NOT NULL CHECK (active IN (0, 1))
    )
    """,
    """
    CREATE TABLE scheduled_dose (
        scheduled_dose_id INTEGER PRIMARY KEY,
        schedule_id INTEGER NOT NULL REFERENCES schedule(schedule_id) ON DELETE RESTRICT,
        due_at TEXT NOT NULL,
        state TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE dose_assignment (
        assignment_id INTEGER PRIMARY KEY,
        scheduled_dose_id INTEGER NOT NULL UNIQUE
            REFERENCES scheduled_dose(scheduled_dose_id) ON DELETE RESTRICT,
        compartment_id TEXT NOT NULL
            REFERENCES removable_compartment(compartment_id) ON DELETE RESTRICT
    )
    """,
    """
    CREATE TABLE compartment_medication (
        compartment_id TEXT NOT NULL
            REFERENCES removable_compartment(compartment_id) ON DELETE RESTRICT,
        medication_id INTEGER NOT NULL
            REFERENCES medication(medication_id) ON DELETE RESTRICT,
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        PRIMARY KEY (compartment_id, medication_id)
    )
    """,
    """
    CREATE TABLE compartment_placement (
        compartment_id TEXT PRIMARY KEY
            REFERENCES removable_compartment(compartment_id) ON DELETE RESTRICT,
        carrier_position INTEGER NOT NULL UNIQUE CHECK (carrier_position BETWEEN 1 AND 12)
    )
    """,
    """
    CREATE TRIGGER compartment_placement_max_11
    BEFORE INSERT ON compartment_placement
    WHEN (SELECT COUNT(*) FROM compartment_placement) >= 11
    BEGIN
        SELECT RAISE(ABORT, 'maximum 11 operational compartment placements');
    END
    """,
    """
    CREATE TABLE carousel_state (
        singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
        position_at_station_a INTEGER NOT NULL CHECK (position_at_station_a BETWEEN 1 AND 12),
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE inspection_event (
        inspection_event_id INTEGER PRIMARY KEY,
        compartment_id TEXT NOT NULL
            REFERENCES removable_compartment(compartment_id) ON DELETE RESTRICT,
        station TEXT NOT NULL,
        outcome TEXT NOT NULL,
        occurred_at TEXT NOT NULL,
        scheduled_dose_id INTEGER
            REFERENCES scheduled_dose(scheduled_dose_id) ON DELETE RESTRICT,
        evidence_reference TEXT
    )
    """,
    """
    CREATE TABLE presentation_event (
        presentation_event_id INTEGER PRIMARY KEY,
        scheduled_dose_id INTEGER NOT NULL
            REFERENCES scheduled_dose(scheduled_dose_id) ON DELETE RESTRICT,
        compartment_id TEXT NOT NULL
            REFERENCES removable_compartment(compartment_id) ON DELETE RESTRICT,
        occurred_at TEXT NOT NULL,
        station TEXT NOT NULL CHECK (station = 'L')
    )
    """,
    """
    CREATE TABLE pickup_event (
        pickup_event_id INTEGER PRIMARY KEY,
        scheduled_dose_id INTEGER NOT NULL
            REFERENCES scheduled_dose(scheduled_dose_id) ON DELETE RESTRICT,
        compartment_id TEXT NOT NULL
            REFERENCES removable_compartment(compartment_id) ON DELETE RESTRICT,
        outcome TEXT NOT NULL,
        occurred_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE alert (
        alert_id INTEGER PRIMARY KEY,
        alert_type TEXT NOT NULL,
        severity TEXT NOT NULL,
        message TEXT NOT NULL,
        created_at TEXT NOT NULL,
        state TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE system_event (
        system_event_id INTEGER PRIMARY KEY,
        event_type TEXT NOT NULL,
        occurred_at TEXT NOT NULL,
        details_json TEXT NOT NULL DEFAULT '{}'
    )
    """,
    "CREATE INDEX idx_schedule_patient ON schedule(patient_id)",
    "CREATE INDEX idx_schedule_medication ON schedule(medication_id)",
    "CREATE INDEX idx_scheduled_dose_due_at ON scheduled_dose(due_at)",
    "CREATE INDEX idx_scheduled_dose_state ON scheduled_dose(state)",
    "CREATE INDEX idx_inspection_event_dose ON inspection_event(scheduled_dose_id)",
    "CREATE INDEX idx_presentation_event_dose ON presentation_event(scheduled_dose_id)",
    "CREATE INDEX idx_pickup_event_dose ON pickup_event(scheduled_dose_id)",
)


def apply(connection: sqlite3.Connection) -> None:
    """Apply the initial schema within the caller-owned migration transaction."""

    for statement in STATEMENTS:
        connection.execute(statement)
