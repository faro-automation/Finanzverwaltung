"""Topf: the virtual assignment of money to a purpose."""

from decimal import Decimal
from enum import Enum
from typing import Self

from finance_manager.model.config import UserConfig
from finance_manager.model.errors import (
    TopfAlreadyAufgeloestError,
    TopfRenameNotAfterLastRenameError,
    TopfValueNotZeroError,
)
from finance_manager.model.geldort import Geldort
from finance_manager.model.money import Value
from finance_manager.model.month import Month


class TopfStatus(Enum):
    """Whether a Topf is still in use."""

    ACTIVE = "active"
    AUFGELOEST = "aufgeloest"


class Topf:
    """A purpose that money is assigned to, independent of where it actually is.

    The name identifies the Topf: it is chosen by the user and unique per user.
    A Topf can be renamed from a given month on; the names used before stay
    known for the months they applied to and stay reserved, so no other Topf
    can take them.
    The main_geldort is where the Topf's money should ideally be.
    The geldort_values say how much of the Topf's money is at which Geldort,
    keyed by the Geldort's identifier. A Geldort whose value reaches zero is
    removed. The actual value of the Topf is always the sum of these values;
    it may be negative.
    """

    def __init__(
        self,
        config: UserConfig,
        name: str,
        main_geldort: Geldort,
        geldort_values: dict[str, Value] | None = None,
    ) -> None:
        config.register_topf_name(name)
        self._first_name = name
        self._renames: list[tuple[Month, str]] = []
        self._main_geldort = main_geldort
        self._geldort_values = {
            identifier: value
            for identifier, value in (geldort_values or {}).items()
            if not value.is_zero
        }
        self._status = TopfStatus.ACTIVE

    @classmethod
    def restore(
        cls,
        first_name: str,
        renames: tuple[tuple[Month, str], ...],
        main_geldort: Geldort,
        geldort_values: dict[str, Value],
        status: TopfStatus,
    ) -> Self:
        """Rebuild a stored Topf without reserving its names again."""
        # __new__ makes the object without calling __init__, so no name is
        # registered; the stored UserConfig already holds all names.
        topf = cls.__new__(cls)
        topf._first_name = first_name
        topf._renames = list(renames)
        topf._main_geldort = main_geldort
        topf._geldort_values = dict(geldort_values)
        topf._status = status
        return topf

    @property
    def name(self) -> str:
        """The current name: the one from the latest rename, or the first name."""
        return self._renames[-1][1] if self._renames else self._first_name

    @property
    def first_name(self) -> str:
        """The name the Topf was created with."""
        return self._first_name

    @property
    def renames(self) -> tuple[tuple[Month, str], ...]:
        """Every rename as month it applies from and new name, oldest first."""
        return tuple(self._renames)

    @property
    def main_geldort(self) -> Geldort:
        """Where the Topf's money should ideally be."""
        return self._main_geldort

    @property
    def geldort_values(self) -> dict[str, Value]:
        """A copy of how much is at which Geldort; change it with add_geldort_value."""
        return dict(self._geldort_values)

    @property
    def status(self) -> TopfStatus:
        """Whether the Topf is active or aufgelöst."""
        return self._status

    @property
    def is_active(self) -> bool:
        """Whether the Topf can still receive money."""
        return self._status is TopfStatus.ACTIVE

    def get_name(self, month: Month) -> str:
        """Return the name that applied in the given month."""
        name = self._first_name
        for valid_from, new_name in self._renames:
            if valid_from <= month:
                name = new_name
        return name

    def rename(self, config: UserConfig, new_name: str, valid_from: Month) -> None:
        """Rename the Topf from the given month on.

        The new name must not be taken yet, and the month must come after the
        month of the latest rename.
        """
        if self._renames and valid_from <= self._renames[-1][0]:
            raise TopfRenameNotAfterLastRenameError(
                self.name, str(self._renames[-1][0])
            )
        config.register_topf_name(new_name)
        self._renames.append((valid_from, new_name))

    def change_main_geldort(self, main_geldort: Geldort) -> None:
        """Set another main Geldort. No money moves."""
        self._main_geldort = main_geldort

    def add_geldort_value(self, geldort: Geldort, value: Value) -> None:
        """Add a value at a Geldort.

        The value is added to what is already there. If the result is zero,
        the Geldort is removed from the Topf.
        """
        identifier = geldort.identifier
        current = self._geldort_values.get(identifier, Value(Decimal(0)))
        new_number = current.number + value.number
        if new_number == 0:
            self._geldort_values.pop(identifier, None)
        else:
            self._geldort_values[identifier] = Value(new_number)

    def get_actual_value(self) -> Value:
        """Return how much money the Topf currently holds: the sum of its values."""
        total = sum(
            (value.number for value in self._geldort_values.values()), Decimal(0)
        )
        return Value(total)

    def is_value_zero(self) -> bool:
        """Whether the actual value is zero, so the Topf could be aufgelöst.

        Values at several Geldorte may add up to zero, e.g. +50 € and -50 €.
        """
        return self.get_actual_value().is_zero

    def aufloesen(self) -> None:
        """Mark the Topf as aufgelöst. Its history is kept.

        Only possible when the actual value is zero; any remaining money must
        first be moved to another Topf with a TopfTransfer.
        """
        if not self.is_active:
            raise TopfAlreadyAufgeloestError(self.name)
        if not self.is_value_zero():
            raise TopfValueNotZeroError(self.name, self.get_actual_value().number)
        self._status = TopfStatus.AUFGELOEST
