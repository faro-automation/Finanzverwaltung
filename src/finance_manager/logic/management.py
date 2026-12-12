"""Management: keeping all Geldorte, Töpfe, Auszüge and salary plans of the user."""

from datetime import date
from decimal import Decimal
from typing import Self

from finance_manager.model.auszug import Auszug, AuszugEntry
from finance_manager.model.config import UserConfig
from finance_manager.model.errors import (
    AufgeloesterTopfInAuszugEntryError,
    AuszugEntryNotFullyAssignedError,
    AuszugNotUnconfirmedError,
    BilanzNotBalancedError,
    DuplicateSalaryPlanError,
    DuplicateTopfInAuszugEntryError,
    EntryPartDirectionMismatchError,
    GeldortNotAtStartValueError,
    GeldortStillMainGeldortError,
    GeldortStillUsedByToepfeError,
    SalaryNotSufficientError,
    SalaryPlanNotFoundError,
    TopfAlreadyAufgeloestError,
    UnconfirmedAuszugExistsError,
)
from finance_manager.model.geldort import (
    Bankkonto,
    Bargeld,
    Geldort,
    Gutscheine,
    Kontoart,
)
from finance_manager.model.money import Value
from finance_manager.model.month import Month
from finance_manager.model.salary import SalaryPlan
from finance_manager.model.topf import Topf
from finance_manager.model.transaction import RealTransaction, TopfTransfer


class Management:
    """Holds all Geldorte and Töpfe of the user and creates new ones.

    Everything is created through this class, so it always knows every
    Geldort and every Topf. It keeps its own UserConfig for identifiers and
    Topf names. Storing the data permanently is not part of this class.

    It also keeps every added Auszug until it is confirmed or discarded, all
    transactions that took effect, and all salary plans.
    """

    def __init__(self) -> None:
        self._config = UserConfig()
        self._geldorte: list[Geldort] = []
        self._toepfe: list[Topf] = []
        self._unconfirmed_auszuege: list[Auszug] = []
        self._real_transactions: list[RealTransaction] = []
        self._topf_transfers: list[TopfTransfer] = []
        self._salary_plans: list[SalaryPlan] = []

    @classmethod
    def restore(
        cls,
        config: UserConfig,
        geldorte: tuple[Geldort, ...],
        toepfe: tuple[Topf, ...],
        real_transactions: tuple[RealTransaction, ...],
        topf_transfers: tuple[TopfTransfer, ...],
        salary_plans: tuple[SalaryPlan, ...],
        unconfirmed_auszuege: tuple[Auszug, ...],
    ) -> Self:
        """Rebuild a stored Management with everything that took effect."""
        management = cls()
        management._config = config
        management._geldorte = list(geldorte)
        management._toepfe = list(toepfe)
        management._real_transactions = list(real_transactions)
        management._topf_transfers = list(topf_transfers)
        management._salary_plans = list(salary_plans)
        management._unconfirmed_auszuege = list(unconfirmed_auszuege)
        return management

    @property
    def config(self) -> UserConfig:
        """The UserConfig with all counters and Topf names, e.g. for storing."""
        return self._config

    @property
    def geldorte(self) -> tuple[Geldort, ...]:
        """All Geldorte in the order they were created."""
        return tuple(self._geldorte)

    @property
    def toepfe(self) -> tuple[Topf, ...]:
        """All Töpfe in the order they were created."""
        return tuple(self._toepfe)

    @property
    def real_transactions(self) -> tuple[RealTransaction, ...]:
        """All RealTransactions in the order they took effect."""
        return tuple(self._real_transactions)

    @property
    def topf_transfers(self) -> tuple[TopfTransfer, ...]:
        """All TopfTransfers in the order they took effect."""
        return tuple(self._topf_transfers)

    @property
    def salary_plans(self) -> tuple[SalaryPlan, ...]:
        """All salary plans in the order they were added."""
        return tuple(self._salary_plans)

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

    def get_toepfe_at(self, geldort: Geldort) -> tuple[Topf, ...]:
        """Return all Töpfe that have a value at this Geldort."""
        return tuple(
            topf for topf in self._toepfe if geldort.identifier in topf.geldort_values
        )

    def get_active_toepfe_with_main_geldort(self, geldort: Geldort) -> tuple[Topf, ...]:
        """Return all active Töpfe that have this Geldort as main Geldort."""
        return tuple(
            topf
            for topf in self._toepfe
            if topf.is_active and topf.main_geldort is geldort
        )

    def close_geldort(self, geldort: Geldort) -> None:
        """Close a Geldort that nothing depends on any more.

        It must have no unconfirmed Auszug, no Topf may have a value there, it
        must not be the main Geldort of an active Topf, and its own value must
        be zero.
        """
        if self.has_unconfirmed_auszug(geldort):
            raise UnconfirmedAuszugExistsError(geldort.identifier)
        toepfe = self.get_toepfe_at(geldort)
        if toepfe:
            raise GeldortStillUsedByToepfeError(
                geldort.identifier, tuple(topf.name for topf in toepfe)
            )
        main_toepfe = self.get_active_toepfe_with_main_geldort(geldort)
        if main_toepfe:
            raise GeldortStillMainGeldortError(
                geldort.identifier, tuple(topf.name for topf in main_toepfe)
            )
        geldort.close()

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
        self._check_is_unconfirmed(auszug)
        self._unconfirmed_auszuege.remove(auszug)

    def confirm_auszug(self, auszug: Auszug) -> None:
        """Check an unconfirmed Auszug and let all its lines take effect.

        If a check fails, its error is raised and nothing changes, so the
        Auszug can be corrected and confirmed again.
        """
        self._check_is_unconfirmed(auszug)
        check_entries(auszug)
        if not self.is_bilanz_balanced(auszug):
            raise BilanzNotBalancedError(
                auszug.geldort.identifier, auszug.end_value.number
            )
        for entry in auszug.entries:
            self._record_transactions(entry, auszug.geldort)
            for part in entry.parts:
                part.topf.add_geldort_value(auszug.geldort, part.value)
        auszug.geldort.set_actual_value(auszug.end_value)
        self._unconfirmed_auszuege.remove(auszug)

    def is_bilanz_balanced(self, auszug: Auszug) -> bool:
        """Whether the Töpfe at the Geldort plus all lines give the end value."""
        identifier = auszug.geldort.identifier
        toepfe_number = sum(
            (
                topf.geldort_values[identifier].number
                for topf in self.get_toepfe_at(auszug.geldort)
            ),
            Decimal(0),
        )
        entries_number = sum(
            (entry.value.number for entry in auszug.entries), Decimal(0)
        )
        return toepfe_number + entries_number == auszug.end_value.number

    def transfer_between_toepfe(
        self,
        value: Value,
        transaction_date: date,
        source: Topf,
        target: Topf,
        geldort: Geldort,
    ) -> None:
        """Move money from one Topf to another at the same Geldort, right away.

        The value of the Geldort stays the same. The source may become
        negative: that is how the user borrows from a Topf.
        """
        check_toepfe_are_active((source, target))
        transfer = TopfTransfer(
            self._config, value, transaction_date, source, target, geldort
        )
        self._apply_topf_transfer(transfer)

    def add_salary_plan(self, plan: SalaryPlan) -> None:
        """Keep a SalaryPlan. Only one plan can start in the same month."""
        self._check_no_plan_starts_in(plan.valid_from)
        self._salary_plans.append(plan)

    def change_salary_plan_start(self, plan: SalaryPlan, valid_from: Month) -> None:
        """Let a plan start in another month, in which no other plan may start.

        Salaries that were already split stay as they are.
        """
        if valid_from != plan.valid_from:
            self._check_no_plan_starts_in(valid_from)
        plan.change_valid_from(valid_from)

    def get_salary_plan(self, month: Month) -> SalaryPlan:
        """Return the plan valid in this month: the latest that has started by then."""
        started_plans = [
            plan for plan in self._salary_plans if plan.valid_from <= month
        ]
        if not started_plans:
            raise SalaryPlanNotFoundError(str(month))
        return max(started_plans, key=lambda plan: plan.valid_from)

    def split_salary(self, month: Month, transaction_date: date) -> None:
        """Split the salary that actually arrived by the plan valid in this month.

        The month is the one the salary is meant for; the transaction_date may
        be earlier, e.g. at the end of the month before.
        What arrived is everything the salary Topf holds at the Geldort of the
        salary. Every Topf gets its planned part, the remainder_topf gets the
        rest. All money stays at that Geldort; moving it to the Geldort of a
        part is a real booking and comes with the Auszüge.

        If the money does not cover all parts or another check fails, an error
        is raised and nothing is split.
        """
        plan = self.get_salary_plan(month)
        salary = plan.salary
        arrived_value = salary.topf.geldort_values.get(
            salary.geldort.identifier, Value(Decimal(0))
        )
        allocated_value = plan.get_allocated_value()
        remainder = Value(arrived_value.number - allocated_value.number)
        if remainder.is_negative:
            raise SalaryNotSufficientError(arrived_value.number, allocated_value.number)
        shares = [(part.topf, part.get_value()) for part in plan.allocation]
        shares.append((plan.remainder_topf, remainder))
        check_toepfe_are_active((salary.topf, *(topf for topf, _ in shares)))
        # Create all transfers first: if one is invalid, none has taken effect.
        transfers = [
            TopfTransfer(
                self._config,
                value,
                transaction_date,
                source=salary.topf,
                target=topf,
                geldort=salary.geldort,
            )
            for topf, value in shares
            if not value.is_zero
        ]
        for transfer in transfers:
            self._apply_topf_transfer(transfer)

    def _apply_topf_transfer(self, transfer: TopfTransfer) -> None:
        """Move the money of a transfer from its source to its target and keep it."""
        transfer.source.add_geldort_value(
            transfer.geldort, Value(-transfer.value.number)
        )
        transfer.target.add_geldort_value(transfer.geldort, transfer.value)
        self._topf_transfers.append(transfer)

    def _check_no_plan_starts_in(self, month: Month) -> None:
        """Raise an error if a kept SalaryPlan already starts in this month."""
        if any(plan.valid_from == month for plan in self._salary_plans):
            raise DuplicateSalaryPlanError(str(month))

    def _check_is_unconfirmed(self, auszug: Auszug) -> None:
        """Raise an error if this Auszug is not waiting for confirmation."""
        if auszug not in self._unconfirmed_auszuege:
            raise AuszugNotUnconfirmedError(auszug.geldort.identifier)

    def _record_transactions(self, entry: AuszugEntry, geldort: Geldort) -> None:
        """Keep a line as RealTransaction in its first Topf, the rest as splits.

        A line with value zero has no parts and therefore no Topf.
        """
        main_topf = entry.parts[0].topf if entry.parts else None
        transaction = RealTransaction(
            self._config,
            entry.value,
            entry.transaction_date,
            geldort,
            entry.statement_text,
            entry.get_mark(),
            main_topf,
        )
        self._real_transactions.append(transaction)
        for part in entry.parts[1:]:
            split = TopfTransfer(
                self._config,
                Value(abs(part.value.number)),
                entry.transaction_date,
                source=entry.parts[0].topf,
                target=part.topf,
                geldort=geldort,
                split_of=transaction,
            )
            self._topf_transfers.append(split)


def check_toepfe_are_active(toepfe: tuple[Topf, ...]) -> None:
    """Raise an error if one of these Töpfe is aufgelöst."""
    for topf in toepfe:
        if not topf.is_active:
            raise TopfAlreadyAufgeloestError(topf.name)


def check_entries(auszug: Auszug) -> None:
    """Raise an error naming all affected lines if a line is assigned wrongly."""
    entries = auszug.entries
    not_fully_assigned = [entry for entry in entries if not entry.is_fully_assigned]
    if not_fully_assigned:
        raise AuszugEntryNotFullyAssignedError(get_statement_texts(not_fully_assigned))
    with_duplicate = [entry for entry in entries if not entry.has_each_topf_once]
    if with_duplicate:
        raise DuplicateTopfInAuszugEntryError(get_statement_texts(with_duplicate))
    mismatched = [entry for entry in entries if not entry.has_matching_directions]
    if mismatched:
        raise EntryPartDirectionMismatchError(get_statement_texts(mismatched))
    with_aufgeloest = [entry for entry in entries if not entry.has_only_active_toepfe]
    if with_aufgeloest:
        raise AufgeloesterTopfInAuszugEntryError(get_statement_texts(with_aufgeloest))


def get_statement_texts(entries: list[AuszugEntry]) -> tuple[str, ...]:
    """Return the statement texts of these lines."""
    return tuple(entry.statement_text for entry in entries)
