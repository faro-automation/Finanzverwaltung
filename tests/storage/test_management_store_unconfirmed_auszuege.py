from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from finance_manager.logic.management import Management
from finance_manager.model import (
    Auszug,
    AuszugEntry,
    EntryPart,
    Kontoart,
    TransactionMark,
    Value,
)
from finance_manager.model.errors import AuszugValuesDoNotAddUpError
from finance_manager.storage.database import Database
from finance_manager.storage.management_store import load_management, save_management

DAY = date(2026, 3, 14)


def euro(number: str) -> Value:
    return Value(Decimal(number))


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Database]:
    database = Database(tmp_path / "finance.sqlite3")
    yield database
    database.close()


def make_household() -> Management:
    """Unconfirmed Auszüge for the Girokonto and the Schublade.

    The Girokonto's Einkauf is split into Essen and Drogerie, its Rückzahlung
    is not assigned yet. The Schublade's line is fully assigned.
    """
    management = Management()
    girokonto = management.create_bankkonto("Alltag", "ING", Kontoart.GIROKONTO)
    schublade = management.create_bargeld("Schublade")
    essen = management.create_topf("Essen", girokonto)
    drogerie = management.create_topf("Drogerie", girokonto)
    einkauf = AuszugEntry(
        euro("-42.00"),
        DAY,
        "Einkauf",
        parts=(EntryPart(essen, euro("-30.00")), EntryPart(drogerie, euro("-12.00"))),
    )
    rueckzahlung = AuszugEntry(
        euro("20.00"), date(2026, 3, 16), "Rückzahlung", TransactionMark.RUECKZAHLUNG
    )
    management.add_auszug(
        Auszug(girokonto, euro("0.00"), euro("-22.00"), (einkauf, rueckzahlung))
    )
    bargeld = AuszugEntry(
        euro("50.00"), DAY, "Startbestand", parts=(EntryPart(essen, euro("50.00")),)
    )
    management.add_auszug(Auszug(schublade, euro("0.00"), euro("50.00"), (bargeld,)))
    return management


@pytest.fixture
def loaded(database: Database) -> Management:
    """The household after saving and loading it again."""
    save_management(database, make_household())
    return load_management(database)


def test_unconfirmed_auszuege_are_loaded_in_order(loaded: Management) -> None:
    geldorte = [auszug.geldort for auszug in loaded.get_unconfirmed_auszuege()]

    assert geldorte == list(loaded.geldorte)


def test_auszug_keeps_start_and_end_value(loaded: Management) -> None:
    girokonto_auszug = loaded.get_unconfirmed_auszuege()[0]

    assert girokonto_auszug.start_value == euro("0.00")
    assert girokonto_auszug.end_value == euro("-22.00")


def test_entries_keep_their_order_value_date_text_and_mark(
    loaded: Management,
) -> None:
    einkauf, rueckzahlung = loaded.get_unconfirmed_auszuege()[0].entries

    assert (einkauf.statement_text, einkauf.value, einkauf.get_mark()) == (
        "Einkauf",
        euro("-42.00"),
        None,
    )
    assert rueckzahlung.transaction_date == date(2026, 3, 16)
    assert rueckzahlung.get_mark() is TransactionMark.RUECKZAHLUNG


def test_split_is_kept_in_order(loaded: Management) -> None:
    essen, drogerie = loaded.toepfe
    einkauf = loaded.get_unconfirmed_auszuege()[0].entries[0]

    assert einkauf.parts == (
        EntryPart(essen, euro("-30.00")),
        EntryPart(drogerie, euro("-12.00")),
    )


def test_line_without_split_stays_unassigned(loaded: Management) -> None:
    rueckzahlung = loaded.get_unconfirmed_auszuege()[0].entries[1]

    assert rueckzahlung.parts == ()
    assert not rueckzahlung.is_fully_assigned


def test_loaded_auszug_can_be_completed_and_confirmed(loaded: Management) -> None:
    essen = loaded.toepfe[0]
    auszug = loaded.get_unconfirmed_auszuege()[0]
    auszug.entries[1].replace_parts((EntryPart(essen, euro("20.00")),))

    loaded.confirm_auszug(auszug)

    assert loaded.geldorte[0].get_actual_value() == euro("-22.00")


def test_confirmed_auszug_is_stored_as_transactions_only(
    database: Database,
) -> None:
    management = make_household()
    management.confirm_auszug(management.get_unconfirmed_auszuege()[1])

    save_management(database, management)
    loaded = load_management(database)

    assert len(loaded.get_unconfirmed_auszuege()) == 1
    assert [t.statement_text for t in loaded.real_transactions] == ["Startbestand"]


def test_stored_auszug_that_does_not_add_up_is_rejected(database: Database) -> None:
    save_management(database, make_household())
    database.connection.execute("UPDATE unconfirmed_auszug SET end_value = '1.00'")

    with pytest.raises(AuszugValuesDoNotAddUpError):
        load_management(database)
