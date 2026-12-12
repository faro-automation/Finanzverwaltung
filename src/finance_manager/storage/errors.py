"""Errors raised when the stored data cannot be used."""


class StorageError(Exception):
    """Base class for all storage errors."""


class DatabaseVersionTooNewError(StorageError):
    """Raised when a database file comes from a newer version of the program."""

    def __init__(self, file_version: int, supported_version: int) -> None:
        super().__init__(
            f"The database has schema version {file_version}, but this program "
            f"only knows up to version {supported_version}; use a newer program"
        )
