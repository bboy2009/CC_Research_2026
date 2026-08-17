"""SQLite database connection and schema initialization."""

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
