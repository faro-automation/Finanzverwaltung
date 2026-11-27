import pytest

from finance_manager.logic.management import Management
from finance_manager.model import Kontoart
from finance_manager.model.errors import DuplicateTopfNameError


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
