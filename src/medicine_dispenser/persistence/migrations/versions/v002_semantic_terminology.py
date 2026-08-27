"""Version 2: semantic terminology migration to Container / Carrier Slot / Base Position."""

import sqlite3

VERSION = 2
NAME = "semantic_terminology"

STATEMENTS: tuple[str, ...] = (
    "DROP TRIGGER IF EXISTS compartment_placement_max_11",
    "ALTER TABLE removable_compartment RENAME TO container",
    "ALTER TABLE container RENAME COLUMN compartment_id TO container_id",
    "ALTER TABLE dose_assignment RENAME COLUMN compartment_id TO container_id",
    "ALTER TABLE compartment_medication RENAME TO container_medication",
    "ALTER TABLE container_medication RENAME COLUMN compartment_id TO container_id",
    "ALTER TABLE compartment_placement RENAME TO container_placement",
    "ALTER TABLE container_placement RENAME COLUMN compartment_id TO container_id",
    "ALTER TABLE container_placement RENAME COLUMN carrier_position TO carrier_slot",
    "ALTER TABLE carousel_state RENAME COLUMN position_at_station_a TO slot_at_position_a",
    "ALTER TABLE inspection_event RENAME COLUMN compartment_id TO container_id",
    "ALTER TABLE inspection_event RENAME COLUMN station TO base_position",
    "ALTER TABLE presentation_event RENAME COLUMN compartment_id TO container_id",
    "ALTER TABLE presentation_event RENAME COLUMN station TO base_position",
    "ALTER TABLE pickup_event RENAME COLUMN compartment_id TO container_id",
    """
    CREATE TRIGGER container_placement_max_11
    BEFORE INSERT ON container_placement
    WHEN (SELECT COUNT(*) FROM container_placement) >= 11
    BEGIN
        SELECT RAISE(ABORT, 'maximum 11 operational container placements');
    END
    """,
)


def apply(connection: sqlite3.Connection) -> None:
    for statement in STATEMENTS:
        connection.execute(statement)
