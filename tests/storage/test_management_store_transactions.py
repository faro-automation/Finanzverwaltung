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
    """A confirmed Auszug with a split, a line without Topf and an Auslage.

    Afterwards 100 € are moved from Urlaub to Essen.
    """
    management = Management()
    girokonto = management.create_bankkonto("Alltag", "ING", Kontoart.GIROKONTO)
    urlaub = management.create_topf("Urlaub", girokonto)
    essen = management.create_topf("Essen", girokonto)
    entries = (
        AuszugEntry(
            euro("1000.00"),
            DAY,
            "Startbestand",
            parts=(EntryPart(urlaub, euro("700.00")), EntryPart(essen, euro("300.00"))),
        ),
        AuszugEntry(euro("0.00"), DAY, "Storno"),
        AuszugEntry(
            euro("-50.00"),
            date(2026, 3, 20),
            "Geschenk",
            TransactionMark.AUSLAGE,
            parts=(EntryPart(essen, euro("-50.00")),),
        ),
    )
    auszug = Auszug(girokonto, euro("0.00"), euro("950.00"), entries)
    management.add_auszug(auszug)
    management.confirm_auszug(auszug)
    management.transfer_between_toepfe(
        euro("100.00"), date(2026, 3, 21), urlaub, essen, girokonto
    )
    return management


@pytest.fixture
def loaded(database: Database) -> Management:
    """The household after saving and loading it again."""
    save_management(database, make_household())
    return load_management(database)


def test_real_transactions_are_loaded_in_order(loaded: Management) -> None:
    texts = [transaction.statement_text for transaction in loaded.real_transactions]

    assert texts == ["Startbestand", "Storno", "Geschenk"]


def test_real_transaction_keeps_identifier_value_and_date(
    loaded: Management,
) -> None:
    geschenk = loaded.real_transactions[2]

    assert (geschenk.identifier, geschenk.value, geschenk.transaction_date) == (
        "2026_03_0003",
        euro("-50.00"),
        date(2026, 3, 20),
    )


def test_real_transaction_keeps_geldort_topf_and_mark(loaded: Management) -> None:
    girokonto = loaded.geldorte[0]
    _, essen = loaded.toepfe
    geschenk = loaded.real_transactions[2]

    assert geschenk.geldort is girokonto
    assert geschenk.topf is essen
    assert geschenk.get_mark() is TransactionMark.AUSLAGE


def test_real_transaction_without_topf_and_mark_stays_so(
    loaded: Management,
) -> None:
    storno = loaded.real_transactions[1]

    assert storno.topf is None
    assert storno.get_mark() is None


def test_split_keeps_its_toepfe_and_the_transaction_it_splits(
    loaded: Management,
) -> None:
    urlaub, essen = loaded.toepfe
    startbestand = loaded.real_transactions[0]
    split = loaded.topf_transfers[0]

    assert (split.source, split.target, split.value) == (urlaub, essen, euro("300.00"))
    assert split.split_of is startbestand


def test_plain_transfer_keeps_identifier_date_and_geldort(
    loaded: Management,
) -> None:
    transfer = loaded.topf_transfers[1]

    assert transfer.identifier == "2026_03_Urlaub_0002"
    assert transfer.transaction_date == date(2026, 3, 21)
    assert transfer.geldort is loaded.geldorte[0]
    assert transfer.split_of is None


def test_transaction_identifiers_keep_counting_after_loading(
    loaded: Management,
) -> None:
    urlaub, essen = loaded.toepfe

    loaded.transfer_between_toepfe(
        euro("1.00"), DAY, urlaub, essen, urlaub.main_geldort
    )

    assert loaded.topf_transfers[-1].identifier == "2026_03_Urlaub_0003"


def test_transfer_with_a_topf_aufgeloest_since_can_be_loaded(
    database: Database,
) -> None:
    management = make_household()
    urlaub = management.toepfe[0]
    management.transfer_between_toepfe(
        euro("600.00"), DAY, urlaub, management.toepfe[1], urlaub.main_geldort
    )
    urlaub.aufloesen()
    save_management(database, management)

    loaded = load_management(database)

    assert len(loaded.topf_transfers) == 3
