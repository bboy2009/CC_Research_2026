"""Small deterministic SQLite migration runner."""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from medicine_dispenser.persistence.migrations.versions import v001_initial_schema


@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    name: str
    apply: Callable[[sqlite3.Connection], None]


MIGRATIONS: tuple[Migration, ...] = (
    Migration(
        version=v001_initial_schema.VERSION,
        name=v001_initial_schema.NAME,
        apply=v001_initial_schema.apply,
    ),
)


def _ensure_version_table(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_version (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )
        """
    )


def current_schema_version(connection: sqlite3.Connection) -> int:
    """Return the highest successfully applied migration version."""

    _ensure_version_table(connection)
    row = connection.execute(
        "SELECT COALESCE(MAX(version), 0) AS version FROM schema_version"
    ).fetchone()
    if row is None:
        return 0
    return int(row["version"])


def run_migrations(connection: sqlite3.Connection) -> int:
    """Apply all pending migrations in ascending version order."""

    _ensure_version_table(connection)
    connection.commit()

    try:
        # Acquire the write lock before checking the current version so two startup
        # processes cannot both decide that the same migration is pending.
        connection.execute("BEGIN IMMEDIATE")
        applied_version = current_schema_version(connection)

        for migration in MIGRATIONS:
            if migration.version <= applied_version:
                continue

            migration.apply(connection)
            connection.execute(
                "INSERT INTO schema_version(version, name, applied_at) VALUES (?, ?, ?)",
                (migration.version, migration.name, datetime.now(UTC).isoformat()),
            )
            applied_version = migration.version

        connection.commit()
        return applied_version
    except Exception:
        connection.rollback()
        raise
