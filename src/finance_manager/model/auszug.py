"""Auszüge: bank statements, or statements made by hand, before they take effect."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from finance_manager.model.errors import AuszugValuesDoNotAddUpError
from finance_manager.model.geldort import Geldort
from finance_manager.model.money import Value
from finance_manager.model.topf import Topf
from finance_manager.model.transaction import TransactionMark


@dataclass(frozen=True)
class EntryPart:
    """The part of an AuszugEntry that belongs to one Topf, e.g. -30 € Lebensmittel."""

    topf: Topf
    value: Value


class AuszugEntry:
    """One line of an Auszug, before it becomes a RealTransaction.

    Its parts say how the value is split into Töpfe, e.g. one shopping trip
    into Lebensmittel and Drogerie. The parts can be replaced until the
    Auszug is confirmed.
    """

    def __init__(
        self,
        value: Value,
        transaction_date: date,
        statement_text: str = "",
        mark: TransactionMark | None = None,
        parts: tuple[EntryPart, ...] = (),
    ) -> None:
        self._value = value
        self._transaction_date = transaction_date
        self._statement_text = statement_text
        self._mark = mark
        self._parts = parts

    @property
    def value(self) -> Value:
        """How much money moves."""
        return self._value

    @property
    def transaction_date(self) -> date:
        """The day of the movement."""
        return self._transaction_date

    @property
    def statement_text(self) -> str:
        """The text from the Auszug."""
        return self._statement_text

    @property
    def parts(self) -> tuple[EntryPart, ...]:
        """How the value is split into Töpfe."""
        return self._parts

    @property
    def is_fully_assigned(self) -> bool:
        """Whether the parts add up to exactly the value of this line."""
        total = sum((part.value.number for part in self._parts), Decimal(0))
        return total == self._value.number

    @property
    def has_each_topf_once(self) -> bool:
        """Whether no Topf appears in more than one part."""
        return len({part.topf for part in self._parts}) == len(self._parts)

    @property
    def has_matching_directions(self) -> bool:
        """Whether every part moves money in the same direction as this line."""
        return all(
            not part.value.is_zero and part.value.is_negative == self._value.is_negative
            for part in self._parts
        )

    @property
    def has_only_active_toepfe(self) -> bool:
        """Whether no part belongs to an aufgelöster Topf."""
        return all(part.topf.is_active for part in self._parts)

    def get_mark(self) -> TransactionMark | None:
        """Return the mark of this line, or None if it is not marked."""
        return self._mark

    def replace_parts(self, parts: tuple[EntryPart, ...]) -> None:
        """Replace the whole split of this line into Töpfe."""
        self._parts = parts


class Auszug:
    """A statement of a Geldort with all its lines, read in or made by hand.

    The Auszug checks itself when it is created: the start value plus all
    lines must give the end value. Otherwise it was read in wrongly and is
    rejected, so a wrong Auszug never gets split into Töpfe.
    """

    def __init__(
        self,
        geldort: Geldort,
        start_value: Value,
        end_value: Value,
        entries: tuple[AuszugEntry, ...],
    ) -> None:
        entries_number = sum((entry.value.number for entry in entries), Decimal(0))
        if start_value.number + entries_number != end_value.number:
            raise AuszugValuesDoNotAddUpError(
                start_value.number, entries_number, end_value.number
            )
        self._geldort = geldort
        self._start_value = start_value
        self._end_value = end_value
        self._entries = entries

    @property
    def geldort(self) -> Geldort:
        """The Geldort this Auszug belongs to."""
        return self._geldort

    @property
    def start_value(self) -> Value:
        """The value of the Geldort at the start of the Auszug."""
        return self._start_value

    @property
    def end_value(self) -> Value:
        """The value of the Geldort at the end of the Auszug."""
        return self._end_value

    @property
    def entries(self) -> tuple[AuszugEntry, ...]:
        """All lines of the Auszug."""
        return self._entries
