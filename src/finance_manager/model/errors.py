"""Domain errors raised when a rule of the financial model is violated."""

from decimal import Decimal


class FinanceError(Exception):
    """Base class for all domain errors."""


class InvalidValueError(FinanceError):
    """Raised when a Value has more decimals than its Currency allows."""

    def __init__(self, number: Decimal, symbol: str, decimal_places: int) -> None:
        super().__init__(
            f"Value {number} {symbol} must not have more than {decimal_places} decimals"
        )


class TransactionValueNotPositiveError(FinanceError):
    """Raised when a TopfTransfer's Value is zero or negative."""

    def __init__(self, number: Decimal) -> None:
        super().__init__(
            f"Transfer value {number} must be positive; "
            "source and target give the direction"
        )


class SameTopfTransferError(FinanceError):
    """Raised when a TopfTransfer has the same Topf as source and target."""

    def __init__(self, topf_name: str) -> None:
        super().__init__(f"Cannot transfer from Topf '{topf_name}' to itself")


class TopfValueNotZeroError(FinanceError):
    """Raised when dissolving a Topf that still holds money or is negative."""

    def __init__(self, topf_name: str, number: Decimal) -> None:
        super().__init__(
            f"Topf '{topf_name}' still has a value of {number}; "
            "balance it with a TopfTransfer before dissolving it"
        )


class TopfAlreadyAufgeloestError(FinanceError):
    """Raised when dissolving or using a Topf that is already aufgelöst."""

    def __init__(self, topf_name: str) -> None:
        super().__init__(f"Topf '{topf_name}' is already aufgelöst")


class GeldortValueNotZeroError(FinanceError):
    """Raised when closing a Geldort that still holds money or is negative."""

    def __init__(self, identifier: str, number: Decimal) -> None:
        super().__init__(
            f"Geldort '{identifier}' still has a value of {number}; "
            "it can only be closed at zero"
        )


class GeldortStillUsedByToepfeError(FinanceError):
    """Raised when closing a Geldort where Töpfe still have a value."""

    def __init__(self, identifier: str, topf_names: tuple[str, ...]) -> None:
        super().__init__(
            f"These Töpfe still have a value at Geldort '{identifier}': "
            + ", ".join(topf_names)
        )


class GeldortStillMainGeldortError(FinanceError):
    """Raised when closing a Geldort that is the main Geldort of active Töpfe."""

    def __init__(self, identifier: str, topf_names: tuple[str, ...]) -> None:
        super().__init__(
            f"Geldort '{identifier}' is still the main Geldort of these Töpfe; "
            "dissolve them or change their main Geldort first: " + ", ".join(topf_names)
        )


class GeldortAlreadyClosedError(FinanceError):
    """Raised when closing a Geldort that is already closed."""

    def __init__(self, identifier: str) -> None:
        super().__init__(f"Geldort '{identifier}' is already closed")


class InvalidMonthError(FinanceError):
    """Raised when a month number is outside 1 to 12."""

    def __init__(self, number: int) -> None:
        super().__init__(f"Month number {number} must be between 1 and 12")


class DuplicateTopfNameError(FinanceError):
    """Raised when a Topf name is already taken by another Topf."""

    def __init__(self, name: str) -> None:
        super().__init__(f"A Topf named '{name}' already exists")


class SalaryAllocationExceedsSalaryError(FinanceError):
    """Raised when the parts of a SalaryPlan add up to more than the salary."""

    def __init__(self, salary: Decimal, allocated: Decimal) -> None:
        super().__init__(
            f"The salary parts add up to {allocated}, which is "
            f"{allocated - salary} more than the salary of {salary}; "
            "reduce the parts or raise the salary"
        )


class SalaryNotSufficientError(FinanceError):
    """Raised when the salary that arrived does not cover all planned parts."""

    def __init__(self, arrived: Decimal, allocated: Decimal) -> None:
        super().__init__(
            f"The salary Topf holds {arrived}, but the salary parts add up to "
            f"{allocated}; {allocated - arrived} is missing"
        )


class DuplicateSalaryPlanError(FinanceError):
    """Raised when adding a second SalaryPlan that starts in the same month."""

    def __init__(self, month: str) -> None:
        super().__init__(f"There is already a salary plan valid from {month} on")


class SalaryPlanNotFoundError(FinanceError):
    """Raised when no SalaryPlan is valid yet in the given month."""

    def __init__(self, month: str) -> None:
        super().__init__(f"There is no salary plan for {month}")


class SalaryPartNotFoundError(FinanceError):
    """Raised when a SalaryPlan has no part for the given Topf."""

    def __init__(self, topf_name: str) -> None:
        super().__init__(f"The salary plan has no part for Topf '{topf_name}'")


class SalaryPartItemNotFoundError(FinanceError):
    """Raised when a SalaryPart has no item with the given name."""

    def __init__(self, topf_name: str, item_name: str) -> None:
        super().__init__(
            f"The salary part for Topf '{topf_name}' has no item '{item_name}'"
        )


class TopfRenameNotAfterLastRenameError(FinanceError):
    """Raised when a rename does not start after the latest rename of a Topf."""

    def __init__(self, topf_name: str, last_rename_month: str) -> None:
        super().__init__(
            f"Topf '{topf_name}' was last renamed from {last_rename_month} on; "
            "a new rename must start in a later month"
        )


class SplitSourceMismatchError(FinanceError):
    """Raised when a split does not start from the Topf of its RealTransaction."""

    def __init__(self, transaction_identifier: str, source_name: str) -> None:
        super().__init__(
            f"A split of transaction {transaction_identifier} must start from "
            f"its Topf, not from '{source_name}'"
        )


class AuszugValuesDoNotAddUpError(FinanceError):
    """Raised when start value plus entries of an Auszug do not give its end value.

    This usually means the Auszug was read in wrongly.
    """

    def __init__(
        self, start_number: Decimal, entries_number: Decimal, end_number: Decimal
    ) -> None:
        super().__init__(
            f"Start value {start_number} plus entries {entries_number} give "
            f"{start_number + entries_number}, not the end value {end_number}; "
            "check whether the Auszug was read in correctly"
        )


class GeldortNotAtStartValueError(FinanceError):
    """Raised when adding an Auszug that does not start at its Geldort's value."""

    def __init__(
        self, identifier: str, actual_number: Decimal, start_number: Decimal
    ) -> None:
        super().__init__(
            f"Geldort '{identifier}' has a value of {actual_number}, but the "
            f"Auszug starts at {start_number}"
        )


class UnconfirmedAuszugExistsError(FinanceError):
    """Raised when a Geldort still has an unconfirmed Auszug.

    Until then, no other Auszug can be added and the Geldort cannot be closed.
    """

    def __init__(self, geldort_identifier: str) -> None:
        super().__init__(
            f"Geldort '{geldort_identifier}' already has an unconfirmed Auszug; "
            "confirm or discard it first"
        )


class AuszugNotUnconfirmedError(FinanceError):
    """Raised when an Auszug is not among the unconfirmed ones.

    It was never added, already discarded or already confirmed.
    """

    def __init__(self, geldort_identifier: str) -> None:
        super().__init__(
            f"This Auszug of Geldort '{geldort_identifier}' is not waiting "
            "for confirmation"
        )


class AuszugEntryNotFullyAssignedError(FinanceError):
    """Raised when the parts of some Auszug lines do not add up to their value."""

    def __init__(self, statement_texts: tuple[str, ...]) -> None:
        super().__init__(
            "These lines are not fully assigned to Töpfe: " + ", ".join(statement_texts)
        )


class DuplicateTopfInAuszugEntryError(FinanceError):
    """Raised when some Auszug lines have several parts for the same Topf."""

    def __init__(self, statement_texts: tuple[str, ...]) -> None:
        super().__init__(
            "These lines contain the same Topf more than once: "
            + ", ".join(statement_texts)
        )


class EntryPartDirectionMismatchError(FinanceError):
    """Raised when parts of some Auszug lines are zero or have the wrong sign."""

    def __init__(self, statement_texts: tuple[str, ...]) -> None:
        super().__init__(
            "These lines have parts that are zero or have the opposite sign: "
            + ", ".join(statement_texts)
        )


class AufgeloesterTopfInAuszugEntryError(FinanceError):
    """Raised when some Auszug lines are assigned to an aufgelöster Topf."""

    def __init__(self, statement_texts: tuple[str, ...]) -> None:
        super().__init__(
            "These lines are assigned to an aufgelöster Topf: "
            + ", ".join(statement_texts)
        )


class BilanzNotBalancedError(FinanceError):
    """Raised when the Töpfe at a Geldort would not match the end of its Auszug."""

    def __init__(self, geldort_identifier: str, end_number: Decimal) -> None:
        super().__init__(
            f"The Töpfe at Geldort '{geldort_identifier}' would not add up to "
            f"the end value {end_number} of the Auszug"
        )


class SplitGeldortMismatchError(FinanceError):
    """Raised when a split is not on the Geldort of its RealTransaction."""

    def __init__(self, transaction_identifier: str, geldort_identifier: str) -> None:
        super().__init__(
            f"A split of transaction {transaction_identifier} must be on its "
            f"Geldort, not on '{geldort_identifier}'"
        )
