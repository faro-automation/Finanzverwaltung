from decimal import Decimal

import pytest

from finance_manager.logic.management import Management
from finance_manager.model import Kontoart, Month, Salary, SalaryPlan, Value
from finance_manager.model.errors import (
    DuplicateSalaryPlanError,
    SalaryPlanNotFoundError,
)

JANUARY = Month(2026, 1)
JULY = Month(2026, 7)


class Household:
    """A plan from January and one from July on, added in reverse order."""

    def __init__(self) -> None:
        self.management = Management()
        girokonto = self.management.create_bankkonto("Giro", "ING", Kontoart.GIROKONTO)
        gehalt = self.management.create_topf("Gehalt", girokonto)
        self.salary = Salary(Value(Decimal("1000.00")), girokonto, gehalt)
        self.freizeit = self.management.create_topf("Freizeit", girokonto)
        self.july_plan = self.make_plan(JULY)
        self.january_plan = self.make_plan(JANUARY)
        self.management.add_salary_plan(self.july_plan)
        self.management.add_salary_plan(self.january_plan)

    def make_plan(self, valid_from: Month) -> SalaryPlan:
        """Return a new plan that starts in this month."""
        return SalaryPlan(self.salary, self.freizeit, valid_from)


@pytest.fixture
def household() -> Household:
    return Household()


@pytest.mark.parametrize("month", [JANUARY, Month(2026, 6)])
def test_plan_is_valid_until_the_next_one_starts(
    household: Household, month: Month
) -> None:
    assert household.management.get_salary_plan(month) is household.january_plan


@pytest.mark.parametrize("month", [JULY, Month(2027, 2)])
def test_latest_started_plan_is_valid(household: Household, month: Month) -> None:
    assert household.management.get_salary_plan(month) is household.july_plan


def test_no_plan_is_found_before_the_first_one_starts(household: Household) -> None:
    with pytest.raises(SalaryPlanNotFoundError, match="2025-12"):
        household.management.get_salary_plan(Month(2025, 12))


def test_second_plan_for_the_same_month_is_rejected(household: Household) -> None:
    with pytest.raises(DuplicateSalaryPlanError, match="2026-07"):
        household.management.add_salary_plan(household.make_plan(JULY))

    assert household.management.get_salary_plan(JULY) is household.july_plan


def test_same_plan_cannot_be_added_twice(household: Household) -> None:
    with pytest.raises(DuplicateSalaryPlanError):
        household.management.add_salary_plan(household.july_plan)


def test_plan_is_valid_from_its_changed_start_on(household: Household) -> None:
    management = household.management

    management.change_salary_plan_start(household.july_plan, Month(2026, 9))

    assert management.get_salary_plan(Month(2026, 8)) is household.january_plan
    assert management.get_salary_plan(Month(2026, 9)) is household.july_plan


def test_start_cannot_be_changed_to_the_start_of_another_plan(
    household: Household,
) -> None:
    with pytest.raises(DuplicateSalaryPlanError):
        household.management.change_salary_plan_start(household.july_plan, JANUARY)

    assert household.july_plan.valid_from == JULY


def test_start_can_be_set_to_the_same_month_again(household: Household) -> None:
    household.management.change_salary_plan_start(household.july_plan, JULY)

    assert household.july_plan.valid_from == JULY
