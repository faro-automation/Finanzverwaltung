import sqlite3
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pytest

from finance_manager.logic.management import Management
from finance_manager.model import (
    Bankkonto,
    Bargeld,
    Geldort,
    GeldortStatus,
    Gutscheine,
    Kontoart,
    Month,
    TopfStatus,
    Value,
)
from finance_manager.model.errors import DuplicateTopfNameError
from finance_manager.storage.database import Database
from finance_manager.storage.management_store import load_management, save_management


def euro(number: str) -> Value:
    return Value(Decimal(number))


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Database]:
    database = Database(tmp_path / "finance.sqlite3")
    yield database
    database.close()


class Household:
    """A Girokonto, a Schublade and closed Gutscheine; Urlaub renamed to Reisen."""

    def __init__(self) -> None:
        self.management = Management()
        self.girokonto = self.management.create_bankkonto(
            "Alltag", "ING", Kontoart.GIROKONTO
        )
        self.schublade = self.management.create_bargeld("Schublade")
        self.gutscheine = self.management.create_gutscheine("Geburtstag")
        self.gutscheine.close()
        self.girokonto.set_actual_value(euro("1200.50"))
        self.schublade.set_actual_value(euro("80.00"))
        self.urlaub = self.management.create_topf("Urlaub", self.girokonto)
        self.urlaub.rename(self.management.config, "Reisen", Month(2027, 3))
        self.urlaub.add_geldort_value(self.girokonto, euro("1300.50"))
        self.urlaub.add_geldort_value(self.schublade, euro("-20.00"))
        self.alt = self.management.create_topf("Alt", self.schublade)
        self.alt.aufloesen()
        self.essen = self.management.create_topf("Essen", self.schublade)
        self.essen.add_geldort_value(self.girokonto, euro("-100.00"))
        self.essen.add_geldort_value(self.schublade, euro("100.00"))


@pytest.fixture
def loaded(database: Database) -> Management:
    """The household after saving and loading it again."""
    save_management(database, Household().management)
    return load_management(database)


def test_empty_file_gives_empty_management(database: Database) -> None:
    management = load_management(database)

    assert management.geldorte == ()
    assert management.toepfe == ()


def test_geldorte_are_loaded_in_order_as_their_class(loaded: Management) -> None:
    classes = [type(geldort) for geldort in loaded.geldorte]

    assert classes == [Bankkonto, Bargeld, Gutscheine]


def test_geldorte_keep_identifier_name_value_and_status(loaded: Management) -> None:
    girokonto, schublade, gutscheine = loaded.geldorte

    assert describe_geldort(girokonto) == (
        "ING_Girokonto_01",
        "Alltag",
        euro("1200.50"),
        GeldortStatus.ACTIVE,
    )
    assert describe_geldort(schublade)[2] == euro("80.00")
    assert gutscheine.status is GeldortStatus.CLOSED


def test_bankkonto_keeps_bank_and_kontoart(loaded: Management) -> None:
    girokonto = loaded.geldorte[0]

    assert isinstance(girokonto, Bankkonto)
    assert (girokonto.bank, girokonto.kontoart) == ("ING", Kontoart.GIROKONTO)


def test_toepfe_keep_names_renames_and_status(loaded: Management) -> None:
    reisen, alt, essen = loaded.toepfe

    assert (reisen.first_name, reisen.name) == ("Urlaub", "Reisen")
    assert reisen.get_name(Month(2027, 2)) == "Urlaub"
    assert alt.status is TopfStatus.AUFGELOEST
    assert essen.is_active


def test_toepfe_keep_their_main_geldort(loaded: Management) -> None:
    girokonto, schublade, _ = loaded.geldorte
    reisen, _, essen = loaded.toepfe

    assert reisen.main_geldort is girokonto
    assert essen.main_geldort is schublade


def test_toepfe_keep_their_values_per_geldort(loaded: Management) -> None:
    girokonto, schublade, _ = loaded.geldorte
    reisen, alt, essen = loaded.toepfe

    assert reisen.geldort_values == {
        girokonto.identifier: euro("1300.50"),
        schublade.identifier: euro("-20.00"),
    }
    assert alt.geldort_values == {}
    assert essen.get_actual_value() == euro("0.00")


def test_identifiers_keep_counting_after_loading(loaded: Management) -> None:
    zweitkonto = loaded.create_bankkonto("Zweitkonto", "ING", Kontoart.GIROKONTO)

    assert zweitkonto.identifier == "ING_Girokonto_02"


@pytest.mark.parametrize("name", ["Reisen", "Urlaub", "Alt"])
def test_topf_names_stay_reserved_after_loading(loaded: Management, name: str) -> None:
    schublade = loaded.geldorte[1]

    with pytest.raises(DuplicateTopfNameError):
        loaded.create_topf(name, schublade)


def test_saving_again_replaces_the_stored_state(database: Database) -> None:
    household = Household()
    save_management(database, household.management)
    household.management.create_topf("Neu", household.schublade)

    save_management(database, household.management)

    names = [topf.name for topf in load_management(database).toepfe]
    assert names == ["Reisen", "Alt", "Essen", "Neu"]


def test_failed_save_keeps_the_previous_state(database: Database) -> None:
    household = Household()
    save_management(database, household.management)
    unknown = Bargeld(household.management.config, "Unbekannt")
    household.management.create_topf("Waise", unknown)

    with pytest.raises(sqlite3.IntegrityError):
        save_management(database, household.management)

    assert len(load_management(database).toepfe) == 3


def describe_geldort(geldort: Geldort) -> tuple[str, str, Value, GeldortStatus]:
    return (
        geldort.identifier,
        geldort.name,
        geldort.get_actual_value(),
        geldort.status,
    )
