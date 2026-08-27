"""Version 8: correct provenance fabricated by the historical v003 defaults.

v003 is immutable migration history and originally introduced strong defaults for
rows that pre-dated provenance tracking. This forward migration deliberately
moves those legacy/defaulted records to the weakest evidence state.

For placement rows, the correction is intentionally narrowed. A placement is
downgraded only when there is no post-v003 inspection for the same Container.
That preserves placements established legitimately after v003 while still
forcing reconciliation of placements that merely inherited v003's default.
"""

import sqlite3

VERSION = 8
NAME = "provenance_default_correction"


def apply(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        UPDATE inspection_event
        SET authorization_source = 'UNKNOWN',
            identity_provenance = 'UNKNOWN'
        WHERE authorization_source = 'HUMAN_CONFIRMED'
          AND actor_id = 'system'
          AND actor_role = 'SYSTEM'
        """
    )
    connection.execute(
        """
        UPDATE container_placement
        SET trust_state = 'UNTRUSTED',
            identity_provenance = 'UNKNOWN'
        WHERE trust_state = 'ASSERTED'
          AND identity_provenance = 'ASSERTED'
          AND NOT EXISTS (
              SELECT 1
              FROM inspection_event AS inspection
              JOIN schema_version AS migration_v3
                ON migration_v3.version = 3
              WHERE inspection.container_id = container_placement.container_id
                AND datetime(inspection.occurred_at) >= datetime(migration_v3.applied_at)
                AND inspection.identity_provenance IN ('ASSERTED', 'SENSED')
          )
        """
    )
