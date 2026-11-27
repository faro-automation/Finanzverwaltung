"""Management: creating and keeping all Geldorte and Töpfe of the user."""

from finance_manager.model.config import UserConfig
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
    """

    def __init__(self) -> None:
        self._config = UserConfig()
        self._geldorte: list[Geldort] = []
        self._toepfe: list[Topf] = []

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
