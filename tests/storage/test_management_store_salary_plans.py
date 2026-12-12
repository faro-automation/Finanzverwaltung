from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pytest

from finance_manager.logic.management import Management
from finance_manager.model import (
    Kontoart,
    Month,
    Salary,
    SalaryPart,
    SalaryPartItem,
    SalaryPlan,
    Value,
)
from finance_manager.model.errors import SalaryAllocationExceedsSalaryError
from finance_manager.storage.database import Database
from finance_manager.storage.management_store import load_management, save_management

JANUARY = Month(2026, 1)
JULY = Month(2026, 7)


def euro(number: str) -> Value:
    return Value(Decimal(number))


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Database]:
    database = Database(tmp_path / "finance.sqlite3")
    yield database
    database.close()


def make_household() -> Management:
    """A plan from July with two parts, added after an empty plan from January."""
    management = Management()
    girokonto = management.create_bankkonto("Alltag", "ING", Kontoart.GIROKONTO)
    tagesgeld = management.create_bankkonto("Sparen", "ING", Kontoart.TAGESGELDKONTO)
    gehalt = management.create_topf("Gehalt", girokonto)
    versicherungen = management.create_topf("Versicherungen", girokonto)
    urlaub = management.create_topf("Urlaub", tagesgeld)
    freizeit = management.create_topf("Freizeit", girokonto)
    salary = Salary(euro("2500.00"), girokonto, gehalt)
    july_plan = SalaryPlan(
        salary,
        freizeit,
        JULY,
        (
            SalaryPart(
                versicherungen,
                girokonto,
                (
                    SalaryPartItem("KFZ", euro("45.10")),
                    SalaryPartItem("Haftpflicht", euro("6.50")),
                ),
            ),
            SalaryPart(urlaub, tagesgeld, (SalaryPartItem("Sommer", euro("200.00")),)),
        ),
    )
    management.add_salary_plan(july_plan)
    management.add_salary_plan(SalaryPlan(salary, freizeit, JANUARY))
    return management


@pytest.fixture
def loaded(database: Database) -> Management:
    """The household after saving and loading it again."""
    save_management(database, make_household())
    return load_management(database)


def test_salary_plans_are_loaded_in_the_order_they_were_added(
    loaded: Management,
) -> None:
    months = [plan.valid_from for plan in loaded.salary_plans]

    assert months == [JULY, JANUARY]


def test_valid_plan_is_found_after_loading(loaded: Management) -> None:
    assert loaded.get_salary_plan(Month(2026, 3)).allocation == ()
    assert loaded.get_salary_plan(Month(2026, 8)).valid_from == JULY


def test_plan_keeps_salary_and_remainder_topf(loaded: Management) -> None:
    girokonto = loaded.geldorte[0]
    gehalt, _, _, freizeit = loaded.toepfe
    plan = loaded.get_salary_plan(JULY)

    assert plan.salary == Salary(euro("2500.00"), girokonto, gehalt)
    assert plan.remainder_topf is freizeit


def test_parts_keep_their_order_topf_and_geldort(loaded: Management) -> None:
    girokonto, tagesgeld = loaded.geldorte
    _, versicherungen, urlaub, _ = loaded.toepfe
    plan = loaded.get_salary_plan(JULY)

    targets = [(part.topf, part.geldort) for part in plan.allocation]
    assert targets == [(versicherungen, girokonto), (urlaub, tagesgeld)]


def test_items_keep_their_order_name_and_value(loaded: Management) -> None:
    versicherungen = loaded.get_salary_plan(JULY).allocation[0]

    assert versicherungen.items == (
        SalaryPartItem("KFZ", euro("45.10")),
        SalaryPartItem("Haftpflicht", euro("6.50")),
    )


def test_stored_allocation_above_the_salary_is_rejected(database: Database) -> None:
    save_management(database, make_household())
    database.connection.execute("UPDATE salary_plan SET salary_value = '100.00'")

    with pytest.raises(SalaryAllocationExceedsSalaryError):
        load_management(database)
