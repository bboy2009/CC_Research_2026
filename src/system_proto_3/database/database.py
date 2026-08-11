import sqlite3
from pathlib import Path

from src.system_proto_3.database.schema import SCHEMA_SQL


class Database:
    """Own the SQLite connection used by the Vision prototype."""

    def __init__(self, database_file: Path) -> None:
        self._database_file = database_file
        self.connection: sqlite3.Connection | None = None

    def __enter__(self) -> "Database":
        self.connect()
        self.initialize()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        if self.connection is not None and exc_type is not None:
            self.connection.rollback()
        self.close()

    def connect(self) -> None:
        if self.connection is not None:
            return

        self._database_file.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self._database_file, timeout=10.0)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute("PRAGMA busy_timeout = 10000")
        self.connection.execute("PRAGMA journal_mode = WAL")

    def initialize(self) -> None:
        """Create the prototype schema exactly as currently defined."""
        if self.connection is None:
            raise RuntimeError("Database connection is not established.")

        self.connection.executescript(SCHEMA_SQL)
        self.connection.commit()

    def close(self) -> None:
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    @property
    def db(self) -> sqlite3.Connection:
        if self.connection is None:
            raise RuntimeError("Database connection is not open.")
        return self.connection
