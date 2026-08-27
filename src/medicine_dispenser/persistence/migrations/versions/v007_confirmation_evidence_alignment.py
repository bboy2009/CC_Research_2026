"""Version 7: preserve advisory vision evidence and explicit human overrides."""

import sqlite3

VERSION = 7
NAME = "confirmation_evidence_alignment"


def apply(connection: sqlite3.Connection) -> None:
    connection.execute(
        "ALTER TABLE pre_gate_dispense_confirmation ADD COLUMN advisory_decision TEXT"
    )
    connection.execute(
        "ALTER TABLE pre_gate_dispense_confirmation "
        "ADD COLUMN override_acknowledged INTEGER NOT NULL DEFAULT 0"
    )
    connection.execute("ALTER TABLE inspection_event ADD COLUMN advisory_outcome TEXT")
