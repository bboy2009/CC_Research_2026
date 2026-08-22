"""SQLite database connection, initialization, and development reset support."""

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from medicine_dispenser.persistence.migrations import current_schema_version, run_migrations


@dataclass(frozen=True, slots=True)
class Database:
    """Factory for short-lived SQLite connections."""

    database_path: Path
    timeout_seconds: float = 5.0

    def connect(self) -> sqlite3.Connection:
        """Open a configured SQLite connection with foreign keys enabled."""

        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(
            self.database_path,
            timeout=self.timeout_seconds,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    def initialize(self) -> int:
        """Create or migrate the database to the current schema version."""

        connection = self.connect()
        try:
            return run_migrations(connection)
        finally:
            connection.close()

    def schema_version(self) -> int:
        """Return the current schema version without applying pending migrations."""

        connection = self.connect()
        try:
            return current_schema_version(connection)
        finally:
            connection.close()

    def reset_application_data(self) -> None:
        """Delete all runtime/product rows while preserving the migrated schema.

        This method exists for local development and simulator qualification only. It
        intentionally keeps ``schema_version`` so the database remains at the current
        migration level while every product/runtime table returns to an empty state.
        """

        connection = self.connect()
        try:
            rows = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                  AND name NOT LIKE 'sqlite_%'
                  AND name <> 'schema_version'
                ORDER BY name
                """
            ).fetchall()
            table_names = tuple(str(row["name"]) for row in rows)

            connection.execute("PRAGMA foreign_keys = OFF")
            connection.execute("BEGIN IMMEDIATE")
            for table_name in table_names:
                quoted_name = table_name.replace('"', '""')
                connection.execute(f'DELETE FROM "{quoted_name}"')
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.close()
