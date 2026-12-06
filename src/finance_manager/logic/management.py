"""Management: keeping all Geldorte, Töpfe and unconfirmed Auszüge of the user."""

from finance_manager.model.auszug import Auszug
from finance_manager.model.config import UserConfig
from finance_manager.model.errors import (
    AuszugNotUnconfirmedError,
    GeldortNotAtStartValueError,
    UnconfirmedAuszugExistsError,
)
from finance_manager.model.geldort import (
    Bankkonto,
    Bargeld,
    Geldort,
    Gutscheine,
    Kontoart,
)
from finance_manager.model.topf import Topf


class Management:
    """Holds all Geldorte and Töpfe of the user and creates new ones.

    Everything is created through this class, so it always knows every
    Geldort and every Topf. It keeps its own UserConfig for identifiers and
    Topf names. Storing the data permanently is not part of this class.

    It also keeps every added Auszug until it is confirmed or discarded.
    """

    def __init__(self) -> None:
        self._config = UserConfig()
        self._geldorte: list[Geldort] = []
        self._toepfe: list[Topf] = []
        self._unconfirmed_auszuege: list[Auszug] = []

    @property
    def geldorte(self) -> tuple[Geldort, ...]:
        """All Geldorte in the order they were created."""
        return tuple(self._geldorte)

    @property
    def toepfe(self) -> tuple[Topf, ...]:
        """All Töpfe in the order they were created."""
        return tuple(self._toepfe)

    def create_bankkonto(self, name: str, bank: str, kontoart: Kontoart) -> Bankkonto:
        """Create a Bankkonto, keep it and return it."""
        bankkonto = Bankkonto(self._config, name, bank, kontoart)
        self._geldorte.append(bankkonto)
        return bankkonto

    def create_bargeld(self, name: str) -> Bargeld:
        """Create a Bargeld, e.g. the Schublade, keep it and return it."""
        bargeld = Bargeld(self._config, name)
        self._geldorte.append(bargeld)
        return bargeld

    def create_gutscheine(self, name: str) -> Gutscheine:
        """Create a Gutscheine collection, keep it and return it."""
        gutscheine = Gutscheine(self._config, name)
        self._geldorte.append(gutscheine)
        return gutscheine

    def create_topf(self, name: str, main_geldort: Geldort) -> Topf:
        """Create a Topf, keep it and return it. The name must not be taken."""
        topf = Topf(self._config, name, main_geldort)
        self._toepfe.append(topf)
        return topf

    def get_unconfirmed_auszuege(self) -> tuple[Auszug, ...]:
        """Return all Auszüge that still have to be confirmed, oldest first."""
        return tuple(self._unconfirmed_auszuege)

    def has_unconfirmed_auszug(self, geldort: Geldort) -> bool:
        """Whether an Auszug of this Geldort still has to be confirmed."""
        return any(auszug.geldort is geldort for auszug in self._unconfirmed_auszuege)

    def add_auszug(self, auszug: Auszug) -> None:
        """Keep an Auszug, read in or made by hand, until it is confirmed.

        Its Geldort must not have another unconfirmed Auszug, so the same one
        cannot be added twice. Its start value must be the actual value of its
        Geldort. No value changes yet.
        """
        if self.has_unconfirmed_auszug(auszug.geldort):
            raise UnconfirmedAuszugExistsError(auszug.geldort.identifier)
        actual_value = auszug.geldort.get_actual_value()
        if actual_value != auszug.start_value:
            raise GeldortNotAtStartValueError(
                auszug.geldort.identifier,
                actual_value.number,
                auszug.start_value.number,
            )
        self._unconfirmed_auszuege.append(auszug)

    def discard_auszug(self, auszug: Auszug) -> None:
        """Drop an unconfirmed Auszug, e.g. to read it in again."""
        if auszug not in self._unconfirmed_auszuege:
            raise AuszugNotUnconfirmedError(auszug.geldort.identifier)
        self._unconfirmed_auszuege.remove(auszug)
