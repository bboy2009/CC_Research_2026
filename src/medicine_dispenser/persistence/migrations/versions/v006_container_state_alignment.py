"""Version 6: align persisted Container state axes with SRD v1.10."""

import sqlite3

VERSION = 6
NAME = "container_state_alignment"


def apply(connection: sqlite3.Connection) -> None:
    connection.execute("ALTER TABLE container ADD COLUMN storage_outcome TEXT")
    connection.execute("ALTER TABLE container ADD COLUMN storage_reason TEXT")
    connection.execute(
        "UPDATE container SET content_validity='MATCHED' WHERE content_validity='VERIFIED_MATCH'"
    )
    connection.execute(
        "UPDATE container SET content_validity='MISMATCHED' "
        "WHERE content_validity IN ('NEEDS_REPREPARATION','INSPECTION_FAILED')"
    )
