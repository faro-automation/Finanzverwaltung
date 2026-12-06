from datetime import date
from decimal import Decimal

import pytest

from finance_manager.logic.management import Management
from finance_manager.model import (
    Kontoart,
    Month,
    Salary,
    SalaryPart,
    SalaryPartItem,
    SalaryPlan,
    Topf,
    Value,
)
from finance_manager.model.errors import (
    SalaryNotSufficientError,
    SalaryPlanNotFoundError,
    SameTopfTransferError,
    TopfAlreadyAufgeloestError,
)

MARCH = Month(2026, 3)
DAY = date(2026, 2, 27)


def euro(number: str) -> Value:
    return Value(Decimal(number))


def euros(*numbers: str) -> tuple[Value, ...]:
    return tuple(euro(number) for number in numbers)


class Household:
    """A plan for 1000 €: 200 € Urlaub (Tagesgeldkonto), 300 € Essen, rest Freizeit."""

    def __init__(self) -> None:
        self.management = Management()
        self.girokonto = self.management.create_bankkonto(
            "Giro", "ING", Kontoart.GIROKONTO
        )
        self.tagesgeldkonto = self.management.create_bankkonto(
            "Tagesgeld", "ING", Kontoart.TAGESGELDKONTO
        )
        self.gehalt = self.management.create_topf("Gehalt", self.girokonto)
        self.urlaub = self.management.create_topf("Urlaub", self.tagesgeldkonto)
        self.essen = self.management.create_topf("Essen", self.girokonto)
        self.freizeit = self.management.create_topf("Freizeit", self.girokonto)
        self.plan = SalaryPlan(
            Salary(euro("1000.00"), self.girokonto, self.gehalt),
            remainder_topf=self.freizeit,
            valid_from=Month(2026, 1),
            allocation=(
                SalaryPart(
                    self.urlaub,
                    self.tagesgeldkonto,
                    (SalaryPartItem("Sommerurlaub", euro("200.00")),),
                ),
                SalaryPart(
                    self.essen,
                    self.girokonto,
                    (SalaryPartItem("Einkauf", euro("300.00")),),
                ),
            ),
        )
        self.management.add_salary_plan(self.plan)

    def receive_salary(self, number: str) -> None:
        """Put this value into the salary Topf at the Girokonto."""
        self.girokonto.set_actual_value(euro(number))
        self.gehalt.add_geldort_value(self.girokonto, euro(number))

    def split_salary(self) -> None:
        """Split the salary for March, already at the end of February."""
        self.management.split_salary(MARCH, DAY)

    def get_values(self) -> tuple[Value, ...]:
        """Return what Gehalt, Urlaub, Essen and Freizeit hold, in this order."""
        toepfe: tuple[Topf, ...] = (
            self.gehalt,
            self.urlaub,
            self.essen,
            self.freizeit,
        )
        return tuple(topf.get_actual_value() for topf in toepfe)


@pytest.fixture
def household() -> Household:
    return Household()


@pytest.mark.parametrize(
    ("arrived", "remainder"),
    [("1000.00", "500"), ("1400.00", "900"), ("900.00", "400"), ("500.00", "0")],
)
def test_parts_get_their_plan_and_remainder_topf_the_rest(
    household: Household, arrived: str, remainder: str
) -> None:
    household.receive_salary(arrived)

    household.split_salary()

    assert household.get_values() == euros("0", "200", "300", remainder)


def test_all_money_stays_at_the_geldort_of_the_salary(household: Household) -> None:
    household.receive_salary("1000.00")

    household.split_salary()

    assert household.urlaub.geldort_values == {
        household.girokonto.identifier: euro("200.00")
    }
    assert household.girokonto.get_actual_value() == euro("1000.00")


def test_every_share_is_kept_as_transfer(household: Household) -> None:
    household.receive_salary("1000.00")

    household.split_salary()

    targets = [transfer.target for transfer in household.management.topf_transfers]
    assert targets == [household.urlaub, household.essen, household.freizeit]


def test_money_of_the_salary_topf_at_other_geldorte_is_not_split(
    household: Household,
) -> None:
    household.receive_salary("1000.00")
    household.gehalt.add_geldort_value(household.tagesgeldkonto, euro("50.00"))

    household.split_salary()

    assert household.get_values() == euros("50", "200", "300", "500")


def test_part_without_items_is_skipped(household: Household) -> None:
    household.plan.remove_item(household.urlaub, "Sommerurlaub")
    household.receive_salary("1000.00")

    household.split_salary()

    assert household.get_values() == euros("0", "0", "300", "700")


def test_nothing_is_split_if_the_salary_does_not_cover_all_parts(
    household: Household,
) -> None:
    household.receive_salary("499.99")

    with pytest.raises(SalaryNotSufficientError, match=r"0\.01 is missing"):
        household.split_salary()

    assert household.get_values() == euros("499.99", "0", "0", "0")


def test_salary_cannot_be_split_twice(household: Household) -> None:
    household.receive_salary("1000.00")
    household.split_salary()

    with pytest.raises(SalaryNotSufficientError):
        household.split_salary()

    assert household.get_values() == euros("0", "200", "300", "500")


def test_nothing_is_split_if_a_topf_is_aufgeloest(household: Household) -> None:
    household.receive_salary("1000.00")
    household.essen.aufloesen()

    with pytest.raises(TopfAlreadyAufgeloestError):
        household.split_salary()

    assert household.get_values() == euros("1000", "0", "0", "0")


def test_nothing_is_split_if_one_transfer_is_invalid(household: Household) -> None:
    household.plan.add_part(
        SalaryPart(
            household.gehalt,
            household.girokonto,
            (SalaryPartItem("Gehalt", euro("10.00")),),
        )
    )
    household.receive_salary("1000.00")

    with pytest.raises(SameTopfTransferError):
        household.split_salary()

    assert household.get_values() == euros("1000", "0", "0", "0")
    assert household.management.topf_transfers == ()


def test_split_uses_the_plan_of_the_month_not_of_the_date(
    household: Household,
) -> None:
    household.management.add_salary_plan(
        SalaryPlan(household.plan.salary, household.essen, valid_from=MARCH)
    )
    household.receive_salary("1000.00")

    household.split_salary()

    assert household.get_values() == euros("0", "0", "1000", "0")


def test_nothing_is_split_without_a_plan_for_the_month(household: Household) -> None:
    household.receive_salary("1000.00")

    with pytest.raises(SalaryPlanNotFoundError):
        household.management.split_salary(Month(2025, 12), DAY)

    assert household.get_values() == euros("1000", "0", "0", "0")
