"""Database: the SQLite file that keeps all data of the user."""

import sqlite3
from pathlib import Path

from finance_manager.storage.errors import DatabaseVersionTooNewError
from finance_manager.storage.schema import SCHEMA

# The version of the table layout; raise it whenever the layout changes.
SCHEMA_VERSION = 1

DEFAULT_DATABASE_PATH = Path(__file__).resolve().parents[3] / "data" / "finance.sqlite3"


class Database:
    """An open SQLite file with all data of the user.

    A file that does not exist yet is created with the current schema
    version and all tables. The schema version tells which table layout a
    file has. A file from a newer program version is not opened, so nothing
    in it gets damaged.
    """

    def __init__(self, path: Path) -> None:
        self._connection = sqlite3.connect(path)
        file_version = self.get_schema_version()
        if file_version > SCHEMA_VERSION:
            self.close()
            raise DatabaseVersionTooNewError(file_version, SCHEMA_VERSION)
        if file_version == 0:
            self._set_schema_version(SCHEMA_VERSION)
        # SQLite checks references between tables only when asked to.
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.executescript(SCHEMA)

    @property
    def connection(self) -> sqlite3.Connection:
        """The open connection to the file, for reading and writing tables."""
        return self._connection

    def get_schema_version(self) -> int:
        """Return the schema version of the file; 0 for a new, empty file."""
        # user_version is a number SQLite keeps in the file for the program.
        row = self._connection.execute("PRAGMA user_version").fetchone()
        version: int = row[0]
        return version

    def close(self) -> None:
        """Close the file. The Database cannot be used afterwards."""
        self._connection.close()

    def _set_schema_version(self, version: int) -> None:
        """Write the schema version into the file."""
        self._connection.execute(f"PRAGMA user_version = {version:d}")
