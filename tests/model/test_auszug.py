from datetime import date
from decimal import Decimal

import pytest

from finance_manager.model import (
    Auszug,
    AuszugEntry,
    Bankkonto,
    EntryPart,
    Kontoart,
    Topf,
    UserConfig,
    Value,
)
from finance_manager.model.errors import AuszugValuesDoNotAddUpError

CONFIG = UserConfig()
GIROKONTO = Bankkonto(CONFIG, "Alltag", "ING", Kontoart.GIROKONTO)
LEBENSMITTEL = Topf(CONFIG, "Lebensmittel", main_geldort=GIROKONTO)
DROGERIE = Topf(CONFIG, "Drogerie", main_geldort=GIROKONTO)
DAY = date(2026, 3, 14)


def euro(number: str) -> Value:
    return Value(Decimal(number))


def make_entry(number: str, parts: tuple[EntryPart, ...] = ()) -> AuszugEntry:
    return AuszugEntry(euro(number), DAY, "Einkauf", parts=parts)


def test_entry_with_parts_adding_up_to_its_value_is_fully_assigned() -> None:
    entry = make_entry(
        "-42.00",
        (EntryPart(LEBENSMITTEL, euro("-30.00")), EntryPart(DROGERIE, euro("-12.00"))),
    )

    assert entry.is_fully_assigned


def test_entry_without_parts_is_not_fully_assigned() -> None:
    entry = make_entry("-42.00")

    assert not entry.is_fully_assigned


def test_entry_with_parts_not_adding_up_to_its_value_is_not_fully_assigned() -> None:
    entry = make_entry("-42.00", (EntryPart(LEBENSMITTEL, euro("-30.00")),))

    assert not entry.is_fully_assigned


def test_replace_parts_replaces_the_whole_split() -> None:
    entry = make_entry("-42.00", (EntryPart(LEBENSMITTEL, euro("-42.00")),))
    new_parts = (
        EntryPart(LEBENSMITTEL, euro("-30.00")),
        EntryPart(DROGERIE, euro("-12.00")),
    )

    entry.replace_parts(new_parts)

    assert entry.parts == new_parts


def test_auszug_keeps_its_values_and_entries() -> None:
    einkauf = make_entry("-42.00")
    gehalt = make_entry("2500.00")

    auszug = Auszug(GIROKONTO, euro("100.00"), euro("2558.00"), (einkauf, gehalt))

    assert auszug.geldort is GIROKONTO
    assert auszug.start_value == euro("100.00")
    assert auszug.end_value == euro("2558.00")
    assert auszug.entries == (einkauf, gehalt)


def test_auszug_whose_entries_do_not_lead_to_end_value_is_rejected() -> None:
    with pytest.raises(AuszugValuesDoNotAddUpError):
        Auszug(GIROKONTO, euro("100.00"), euro("60.00"), (make_entry("-42.00"),))


def test_auszug_without_entries_must_end_at_start_value() -> None:
    with pytest.raises(AuszugValuesDoNotAddUpError):
        Auszug(GIROKONTO, euro("100.00"), euro("90.00"), ())
