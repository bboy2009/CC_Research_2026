"""Version 9: structured medication/prescription editing fields."""

import sqlite3

VERSION = 9
NAME = "medication_prescription_editing"

STATEMENTS: tuple[str, ...] = (
    "ALTER TABLE medication ADD COLUMN manufacturer TEXT",
    (
        "ALTER TABLE medication ADD COLUMN strength_value INTEGER "
        "CHECK (strength_value IS NULL OR strength_value > 0)"
    ),
    "ALTER TABLE medication ADD COLUMN strength_unit TEXT",
    ("ALTER TABLE prescription ADD COLUMN meal_relationship TEXT NOT NULL DEFAULT 'NONE'"),
    ("ALTER TABLE prescription ADD COLUMN duration_type TEXT NOT NULL DEFAULT 'LIFETIME'"),
    (
        "ALTER TABLE prescription ADD COLUMN course_quantity INTEGER "
        "CHECK (course_quantity IS NULL OR course_quantity > 0)"
    ),
    (
        "UPDATE prescription "
        "SET duration_type = 'LIMITED', course_quantity = dose_quantity "
        "WHERE end_date IS NOT NULL"
    ),
)


def apply(connection: sqlite3.Connection) -> None:
    for statement in STATEMENTS:
        connection.execute(statement)
