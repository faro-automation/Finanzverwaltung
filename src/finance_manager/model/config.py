"""UserConfig: per-user state, e.g. counters and names that must be unique."""

from datetime import date
from typing import Self

from finance_manager.model.errors import DuplicateTopfNameError


class UserConfig:
    """Everything that belongs to one user and must not be shared between users.

    It holds the counters that number Geldort identifiers, one counter per
    combination of identifier parts, e.g. ("ING", "Tagesgeldkonto"); the
    counters that number RealTransactions, one per month; the counters that
    number TopfTransfers, one per month and source Topf; and the names of
    all Töpfe, because a Topf name identifies the Topf.
    """

    def __init__(self) -> None:
        self._geldort_counters: dict[tuple[str, str], int] = {}
        self._transaction_counters: dict[tuple[int, int], int] = {}
        self._topf_transfer_counters: dict[tuple[int, int, str], int] = {}
        self._topf_names: set[str] = set()

    @classmethod
    def restore(
        cls,
        geldort_counters: dict[tuple[str, str], int],
        transaction_counters: dict[tuple[int, int], int],
        topf_transfer_counters: dict[tuple[int, int, str], int],
        topf_names: set[str],
    ) -> Self:
        """Rebuild a stored UserConfig with all its counters and names."""
        config = cls()
        config._geldort_counters = dict(geldort_counters)
        config._transaction_counters = dict(transaction_counters)
        config._topf_transfer_counters = dict(topf_transfer_counters)
        config._topf_names = set(topf_names)
        return config

    @property
    def geldort_counters(self) -> dict[tuple[str, str], int]:
        """A copy of the counters per combination of Geldort identifier parts."""
        return dict(self._geldort_counters)

    @property
    def transaction_counters(self) -> dict[tuple[int, int], int]:
        """A copy of the RealTransaction counters per year and month."""
        return dict(self._transaction_counters)

    @property
    def topf_transfer_counters(self) -> dict[tuple[int, int, str], int]:
        """A copy of the TopfTransfer counters per year, month and source Topf."""
        return dict(self._topf_transfer_counters)

    @property
    def topf_names(self) -> frozenset[str]:
        """All reserved Topf names, current and old ones."""
        return frozenset(self._topf_names)

    def count_up_geldort(self, identifier_parts: tuple[str, str]) -> int:
        """Increase the counter for these Geldort identifier parts; return it."""
        number = self._geldort_counters.get(identifier_parts, 0) + 1
        self._geldort_counters[identifier_parts] = number
        return number

    def count_up_transaction(self, transaction_date: date) -> int:
        """Increase the counter for the month of this date; return it."""
        month = (transaction_date.year, transaction_date.month)
        number = self._transaction_counters.get(month, 0) + 1
        self._transaction_counters[month] = number
        return number

    def count_up_topf_transfer(self, transaction_date: date, topf_name: str) -> int:
        """Increase the counter for this month and source Topf; return it."""
        key = (transaction_date.year, transaction_date.month, topf_name)
        number = self._topf_transfer_counters.get(key, 0) + 1
        self._topf_transfer_counters[key] = number
        return number

    def register_topf_name(self, name: str) -> None:
        """Reserve a Topf name. Each name can be used only once per user."""
        if name in self._topf_names:
            raise DuplicateTopfNameError(name)
        self._topf_names.add(name)
