import sqlite3
from pathlib import Path
from src.system_proto_2.database.schema import SCHEMA_SQL


class Database:
    """
    SQLite database manager.
    Example
    -------
    with Database(DATABASE_FILE) as database:
        connection = database.connection
    ...
    """

    def __init__(self, database_file: Path) -> None:
        self._database_file = database_file
        self.connection: sqlite3.Connection | None = None


    def __enter__(self):
        """
        Opens the database connection and initializes the schema.
        """
        self.connect()
        self.initialize()
        return self


    def __exit__(self, exc_type, exc_value, traceback) -> None:
        """
        Always closes the database connection when exiting the context.
        """
        self.close()


    def connect(self) -> None:
        """
        Opens a connection to the SQLite database. 
        If the database file does not exist, it will be created.
        """
        self._database_file.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self._database_file)
        self.connection.row_factory = sqlite3.Row   # Enable SQLite foreign key constraints


    def initialize(self) -> None:

        if self.connection is None:
            raise RuntimeError("Database connection is not established.")
        
        self.connection.executescript(SCHEMA_SQL)
        self.connection.commit()


    def close(self) -> None:
        if self.connection is not None:
            self.connection.close()

   
    @property
    def db(self):
        """
        Returns the active SQLite connection.
        Raises RuntimeError if the database has not been opened.
        """

        if self.connection is None:
            raise RuntimeError("Database connection is not open.")

        return self.connection