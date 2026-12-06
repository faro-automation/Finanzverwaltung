from datetime import date
from decimal import Decimal

import pytest

from finance_manager.logic.management import Management
from finance_manager.model import Auszug, AuszugEntry, Geldort, Kontoart, Value
from finance_manager.model.errors import (
    AuszugNotUnconfirmedError,
    DuplicateTopfNameError,
    GeldortNotAtStartValueError,
    UnconfirmedAuszugExistsError,
)


def euro(number: str) -> Value:
    return Value(Decimal(number))


def make_auszug(geldort: Geldort, start: str, end: str) -> Auszug:
    """Make an Auszug with a single line that leads from start to end."""
    entry = AuszugEntry(
        Value(Decimal(end) - Decimal(start)), date(2026, 3, 14), "Einkauf"
    )
    return Auszug(geldort, euro(start), euro(end), (entry,))


def test_new_management_has_no_geldorte_and_no_toepfe() -> None:
    management = Management()

    assert management.geldorte == ()
    assert management.toepfe == ()


def test_created_geldorte_are_kept_in_order() -> None:
    management = Management()

    girokonto = management.create_bankkonto("Alltag", "ING", Kontoart.GIROKONTO)
    schublade = management.create_bargeld("Schublade")
    gutscheine = management.create_gutscheine("Geburtstag")

    assert management.geldorte == (girokonto, schublade, gutscheine)


def test_created_geldorte_get_identifiers() -> None:
    management = Management()

    erstes = management.create_bankkonto("Alltag", "ING", Kontoart.GIROKONTO)
    zweites = management.create_bankkonto("Zweitkonto", "ING", Kontoart.GIROKONTO)

    assert erstes.identifier == "ING_Girokonto_01"
    assert zweites.identifier == "ING_Girokonto_02"


def test_created_topf_is_kept() -> None:
    management = Management()
    girokonto = management.create_bankkonto("Alltag", "ING", Kontoart.GIROKONTO)

    urlaub = management.create_topf("Urlaub", main_geldort=girokonto)

    assert management.toepfe == (urlaub,)
    assert urlaub.main_geldort is girokonto


def test_topf_name_must_be_unique() -> None:
    management = Management()
    girokonto = management.create_bankkonto("Alltag", "ING", Kontoart.GIROKONTO)
    management.create_topf("Urlaub", main_geldort=girokonto)

    with pytest.raises(DuplicateTopfNameError):
        management.create_topf("Urlaub", main_geldort=girokonto)

    assert len(management.toepfe) == 1


def test_each_management_counts_separately() -> None:
    erste = Management()
    zweite = Management()
    erste.create_bankkonto("Alltag", "ING", Kontoart.GIROKONTO)

    konto = zweite.create_bankkonto("Alltag", "ING", Kontoart.GIROKONTO)

    assert konto.identifier == "ING_Girokonto_01"


def test_added_auszug_is_unconfirmed() -> None:
    management = Management()
    schublade = management.create_bargeld("Schublade")
    auszug = make_auszug(schublade, "0.00", "50.00")

    management.add_auszug(auszug)

    assert management.get_unconfirmed_auszuege() == (auszug,)


def test_adding_an_auszug_does_not_change_the_geldort_value() -> None:
    management = Management()
    schublade = management.create_bargeld("Schublade")

    management.add_auszug(make_auszug(schublade, "0.00", "50.00"))

    assert schublade.get_actual_value() == euro("0.00")


def test_auszug_not_starting_at_the_geldort_value_is_rejected() -> None:
    management = Management()
    schublade = management.create_bargeld("Schublade")

    with pytest.raises(GeldortNotAtStartValueError):
        management.add_auszug(make_auszug(schublade, "10.00", "50.00"))

    assert management.get_unconfirmed_auszuege() == ()


def test_second_unconfirmed_auszug_of_a_geldort_is_rejected() -> None:
    management = Management()
    schublade = management.create_bargeld("Schublade")
    auszug = make_auszug(schublade, "0.00", "50.00")
    management.add_auszug(auszug)

    with pytest.raises(UnconfirmedAuszugExistsError):
        management.add_auszug(make_auszug(schublade, "0.00", "50.00"))

    assert management.get_unconfirmed_auszuege() == (auszug,)


def test_different_geldorte_can_each_have_an_unconfirmed_auszug() -> None:
    management = Management()
    schublade = make_auszug(management.create_bargeld("Schublade"), "0.00", "50.00")
    gutscheine = make_auszug(
        management.create_gutscheine("Geburtstag"), "0.00", "20.00"
    )

    management.add_auszug(schublade)
    management.add_auszug(gutscheine)

    assert management.get_unconfirmed_auszuege() == (schublade, gutscheine)


def test_auszug_can_be_added_again_after_discarding() -> None:
    management = Management()
    schublade = management.create_bargeld("Schublade")
    wrong_auszug = make_auszug(schublade, "0.00", "50.00")
    management.add_auszug(wrong_auszug)
    management.discard_auszug(wrong_auszug)
    new_auszug = make_auszug(schublade, "0.00", "60.00")

    management.add_auszug(new_auszug)

    assert management.get_unconfirmed_auszuege() == (new_auszug,)


def test_discarded_auszug_is_dropped() -> None:
    management = Management()
    schublade = management.create_bargeld("Schublade")
    auszug = make_auszug(schublade, "0.00", "50.00")
    management.add_auszug(auszug)

    management.discard_auszug(auszug)

    assert management.get_unconfirmed_auszuege() == ()


def test_auszug_that_was_not_added_cannot_be_discarded() -> None:
    management = Management()
    schublade = management.create_bargeld("Schublade")

    with pytest.raises(AuszugNotUnconfirmedError):
        management.discard_auszug(make_auszug(schublade, "0.00", "50.00"))
