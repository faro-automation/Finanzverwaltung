from datetime import date
from decimal import Decimal

import pytest

from finance_manager.logic.management import Management
from finance_manager.model import Bargeld, Topf, Value
from finance_manager.model.errors import (
    TopfAlreadyAufgeloestError,
    TransactionValueNotPositiveError,
)

DAY = date(2026, 3, 14)


def euro(number: str) -> Value:
    return Value(Decimal(number))


class Household:
    """A Schublade with 100 €, all of it in the Topf Urlaub."""

    def __init__(self) -> None:
        self.management = Management()
        self.schublade: Bargeld = self.management.create_bargeld("Schublade")
        self.urlaub: Topf = self.management.create_topf("Urlaub", self.schublade)
        self.drogerie: Topf = self.management.create_topf("Drogerie", self.schublade)
        self.schublade.set_actual_value(euro("100.00"))
        self.urlaub.add_geldort_value(self.schublade, euro("100.00"))

    def transfer_to_drogerie(self, number: str) -> None:
        """Move this value from Urlaub to Drogerie."""
        self.management.transfer_between_toepfe(
            euro(number), DAY, self.urlaub, self.drogerie, self.schublade
        )


@pytest.fixture
def household() -> Household:
    return Household()


def test_transfer_moves_value_from_source_to_target(household: Household) -> None:
    household.transfer_to_drogerie("30.00")

    assert household.urlaub.get_actual_value() == euro("70.00")
    assert household.drogerie.get_actual_value() == euro("30.00")


def test_transfer_does_not_change_the_geldort_value(household: Household) -> None:
    household.transfer_to_drogerie("30.00")

    assert household.schublade.get_actual_value() == euro("100.00")


def test_transfer_is_kept_without_split(household: Household) -> None:
    household.transfer_to_drogerie("30.00")

    (transfer,) = household.management.topf_transfers
    assert transfer.value == euro("30.00")
    assert transfer.split_of is None


def test_source_may_become_negative(household: Household) -> None:
    household.transfer_to_drogerie("130.00")

    assert household.urlaub.get_actual_value() == euro("-30.00")


def test_emptied_topf_can_be_aufgeloest(household: Household) -> None:
    household.transfer_to_drogerie("100.00")

    household.urlaub.aufloesen()

    assert not household.urlaub.is_active


def test_transfer_with_aufgeloester_topf_is_rejected(household: Household) -> None:
    household.drogerie.aufloesen()

    with pytest.raises(TopfAlreadyAufgeloestError):
        household.transfer_to_drogerie("30.00")

    assert household.urlaub.get_actual_value() == euro("100.00")


def test_rejected_transfer_changes_nothing(household: Household) -> None:
    with pytest.raises(TransactionValueNotPositiveError):
        household.transfer_to_drogerie("-30.00")

    assert household.urlaub.get_actual_value() == euro("100.00")
    assert household.management.topf_transfers == ()
