from datetime import date
from decimal import Decimal

import pytest

from finance_manager.logic.management import Management
from finance_manager.model import (
    Auszug,
    AuszugEntry,
    Bankkonto,
    EntryPart,
    Kontoart,
    Topf,
    Value,
)
from finance_manager.model.errors import (
    AufgeloesterTopfInAuszugEntryError,
    AuszugEntryNotFullyAssignedError,
    AuszugNotUnconfirmedError,
    BilanzNotBalancedError,
    DuplicateTopfInAuszugEntryError,
    EntryPartDirectionMismatchError,
    FinanceError,
)


def euro(number: str) -> Value:
    return Value(Decimal(number))


class Household:
    """A Girokonto with 100 €, all of it in the Topf Lebensmittel."""

    def __init__(self) -> None:
        self.management = Management()
        self.girokonto: Bankkonto = self.management.create_bankkonto(
            "Alltag", "ING", Kontoart.GIROKONTO
        )
        self.lebensmittel: Topf = self.management.create_topf(
            "Lebensmittel", self.girokonto
        )
        self.drogerie: Topf = self.management.create_topf("Drogerie", self.girokonto)
        self.girokonto.set_actual_value(euro("100.00"))
        self.lebensmittel.add_geldort_value(self.girokonto, euro("100.00"))

    def add_auszug(self, number: str, *parts: tuple[Topf, str]) -> Auszug:
        """Add an Auszug with one line of this value, split into these parts."""
        entry = AuszugEntry(
            euro(number),
            date(2026, 3, 14),
            "Einkauf",
            parts=tuple(EntryPart(topf, euro(part)) for topf, part in parts),
        )
        end_value = Value(Decimal("100.00") + Decimal(number))
        auszug = Auszug(self.girokonto, euro("100.00"), end_value, (entry,))
        self.management.add_auszug(auszug)
        return auszug


@pytest.fixture
def household() -> Household:
    return Household()


def assert_rejected(
    household: Household, auszug: Auszug, error: type[FinanceError]
) -> None:
    """Assert that confirming raises this error and changes nothing."""
    with pytest.raises(error):
        household.management.confirm_auszug(auszug)

    assert household.management.get_unconfirmed_auszuege() == (auszug,)
    assert household.management.real_transactions == ()
    assert household.girokonto.get_actual_value() == euro("100.00")


def test_confirming_changes_geldort_and_toepfe(household: Household) -> None:
    auszug = household.add_auszug(
        "-42.00", (household.lebensmittel, "-30.00"), (household.drogerie, "-12.00")
    )

    household.management.confirm_auszug(auszug)

    assert household.girokonto.get_actual_value() == euro("58.00")
    assert household.lebensmittel.get_actual_value() == euro("70.00")
    assert household.drogerie.get_actual_value() == euro("-12.00")


def test_incoming_line_can_be_split(household: Household) -> None:
    auszug = household.add_auszug(
        "50.00", (household.lebensmittel, "20.00"), (household.drogerie, "30.00")
    )

    household.management.confirm_auszug(auszug)

    assert household.lebensmittel.get_actual_value() == euro("120.00")
    assert household.drogerie.get_actual_value() == euro("30.00")


def test_confirmed_auszug_is_no_longer_unconfirmed(household: Household) -> None:
    auszug = household.add_auszug("-42.00", (household.lebensmittel, "-42.00"))

    household.management.confirm_auszug(auszug)

    assert household.management.get_unconfirmed_auszuege() == ()


def test_line_becomes_real_transaction_in_its_first_topf(household: Household) -> None:
    auszug = household.add_auszug(
        "-42.00", (household.lebensmittel, "-30.00"), (household.drogerie, "-12.00")
    )

    household.management.confirm_auszug(auszug)

    (transaction,) = household.management.real_transactions
    assert transaction.value == euro("-42.00")
    assert transaction.statement_text == "Einkauf"
    assert transaction.topf is household.lebensmittel


def test_further_parts_become_splits(household: Household) -> None:
    auszug = household.add_auszug(
        "-42.00", (household.lebensmittel, "-30.00"), (household.drogerie, "-12.00")
    )

    household.management.confirm_auszug(auszug)

    (split,) = household.management.topf_transfers
    assert split.value == euro("12.00")
    assert split.target is household.drogerie
    assert split.split_of is household.management.real_transactions[0]


def test_line_with_value_zero_needs_no_topf(household: Household) -> None:
    auszug = household.add_auszug("0.00")

    household.management.confirm_auszug(auszug)

    assert household.management.real_transactions[0].topf is None


def test_confirmed_auszug_cannot_be_confirmed_again(household: Household) -> None:
    auszug = household.add_auszug("-42.00", (household.lebensmittel, "-42.00"))
    household.management.confirm_auszug(auszug)

    with pytest.raises(AuszugNotUnconfirmedError):
        household.management.confirm_auszug(auszug)


def test_not_fully_assigned_line_is_rejected(household: Household) -> None:
    auszug = household.add_auszug("-42.00", (household.lebensmittel, "-30.00"))

    assert_rejected(household, auszug, AuszugEntryNotFullyAssignedError)


def test_same_topf_twice_in_a_line_is_rejected(household: Household) -> None:
    auszug = household.add_auszug(
        "-42.00", (household.lebensmittel, "-30.00"), (household.lebensmittel, "-12.00")
    )

    assert_rejected(household, auszug, DuplicateTopfInAuszugEntryError)


@pytest.mark.parametrize(("first", "second"), [("-45.00", "3.00"), ("-42.00", "0.00")])
def test_part_with_zero_or_opposite_sign_is_rejected(
    household: Household, first: str, second: str
) -> None:
    auszug = household.add_auszug(
        "-42.00", (household.lebensmittel, first), (household.drogerie, second)
    )

    assert_rejected(household, auszug, EntryPartDirectionMismatchError)


def test_aufgeloester_topf_is_rejected(household: Household) -> None:
    auszug = household.add_auszug("-42.00", (household.drogerie, "-42.00"))
    household.drogerie.aufloesen()

    assert_rejected(household, auszug, AufgeloesterTopfInAuszugEntryError)


def test_toepfe_not_matching_the_end_value_are_rejected(household: Household) -> None:
    auszug = household.add_auszug("-42.00", (household.lebensmittel, "-42.00"))
    household.drogerie.add_geldort_value(household.girokonto, euro("5.00"))

    assert_rejected(household, auszug, BilanzNotBalancedError)


def test_rejected_auszug_can_be_corrected_and_confirmed(household: Household) -> None:
    auszug = household.add_auszug("-42.00")
    with pytest.raises(AuszugEntryNotFullyAssignedError):
        household.management.confirm_auszug(auszug)

    auszug.entries[0].replace_parts(
        (EntryPart(household.lebensmittel, euro("-42.00")),)
    )
    household.management.confirm_auszug(auszug)

    assert household.lebensmittel.get_actual_value() == euro("58.00")
