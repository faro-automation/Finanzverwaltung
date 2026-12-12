import sqlite3
from pathlib import Path

import pytest

from finance_manager.storage.database import SCHEMA_VERSION, Database
from finance_manager.storage.errors import DatabaseVersionTooNewError


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "finance.sqlite3"


def write_schema_version(path: Path, version: int) -> None:
    connection = sqlite3.connect(path)
    connection.execute(f"PRAGMA user_version = {version:d}")
    connection.close()


def test_missing_file_is_created(path: Path) -> None:
    Database(path).close()

    assert path.exists()


def test_new_file_gets_the_current_schema_version(path: Path) -> None:
    database = Database(path)

    assert database.get_schema_version() == SCHEMA_VERSION
    database.close()


def test_existing_file_keeps_its_schema_version(path: Path) -> None:
    Database(path).close()

    database = Database(path)

    assert database.get_schema_version() == SCHEMA_VERSION
    database.close()


def test_file_from_a_newer_program_is_rejected(path: Path) -> None:
    write_schema_version(path, SCHEMA_VERSION + 1)

    with pytest.raises(DatabaseVersionTooNewError):
        Database(path)


def test_rejected_file_is_not_changed(path: Path) -> None:
    write_schema_version(path, SCHEMA_VERSION + 1)
    content = path.read_bytes()

    with pytest.raises(DatabaseVersionTooNewError):
        Database(path)

    assert path.read_bytes() == content
