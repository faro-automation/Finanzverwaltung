"""Saving the whole Management into the database and loading it back."""

import sqlite3
from datetime import date
from decimal import Decimal

from finance_manager.logic.management import Management
from finance_manager.model.auszug import Auszug, AuszugEntry, EntryPart
from finance_manager.model.config import UserConfig
from finance_manager.model.geldort import (
    Bankkonto,
    Bargeld,
    Geldort,
    GeldortStatus,
    Gutscheine,
    Kontoart,
)
from finance_manager.model.money import Currency, Value
from finance_manager.model.month import Month
from finance_manager.model.salary import (
    Salary,
    SalaryPart,
    SalaryPartItem,
    SalaryPlan,
)
from finance_manager.model.topf import Topf, TopfStatus
from finance_manager.model.transaction import (
    RealTransaction,
    TopfTransfer,
    TransactionMark,
)
from finance_manager.storage.database import Database
from finance_manager.storage.schema import TABLES_IN_DELETE_ORDER

BANKKONTO_KIND = "bankkonto"
BARGELD_KIND = "bargeld"
GUTSCHEINE_KIND = "gutscheine"


def save_management(database: Database, management: Management) -> None:
    """Replace everything stored with the current state of the Management.

    Everything is written in one go: if anything fails, the file keeps its
    previous state.
    """
    connection = database.connection
    with connection:  # commits at the end, or rolls back on an error
        for table in TABLES_IN_DELETE_ORDER:
            # Table names cannot be passed as parameters; these are constants.
            connection.execute(f"DELETE FROM {table}")
        save_config(connection, management.config)
        for geldort in management.geldorte:
            save_geldort(connection, geldort)
        for topf in management.toepfe:
            save_topf(connection, topf)
        for transaction in management.real_transactions:
            save_real_transaction(connection, transaction)
        for transfer in management.topf_transfers:
            save_topf_transfer(connection, transfer)
        for plan in management.salary_plans:
            save_salary_plan(connection, plan)
        for auszug in management.get_unconfirmed_auszuege():
            save_unconfirmed_auszug(connection, auszug)


def load_management(database: Database) -> Management:
    """Rebuild the stored Management; an empty file gives an empty Management."""
    connection = database.connection
    geldorte = load_geldorte(connection)
    geldorte_by_identifier = {geldort.identifier: geldort for geldort in geldorte}
    toepfe = load_toepfe(connection, geldorte_by_identifier)
    toepfe_by_first_name = {topf.first_name: topf for topf in toepfe}
    real_transactions = load_real_transactions(
        connection, geldorte_by_identifier, toepfe_by_first_name
    )
    topf_transfers = load_topf_transfers(
        connection,
        geldorte_by_identifier,
        toepfe_by_first_name,
        {transaction.identifier: transaction for transaction in real_transactions},
    )
    salary_plans = load_salary_plans(
        connection, geldorte_by_identifier, toepfe_by_first_name
    )
    return Management.restore(
        load_config(connection),
        geldorte,
        toepfe,
        real_transactions,
        topf_transfers,
        salary_plans,
        load_unconfirmed_auszuege(
            connection, geldorte_by_identifier, toepfe_by_first_name
        ),
    )


def get_value_columns(value: Value) -> tuple[str, str]:
    """Return number and Currency name of a Value, as they are stored."""
    return (str(value.number), value.currency.name)


def restore_value(number: str, currency: str) -> Value:
    """Rebuild a Value from its stored number and Currency name."""
    return Value(Decimal(number), Currency[currency])


def save_config(connection: sqlite3.Connection, config: UserConfig) -> None:
    """Write all counters and Topf names of the UserConfig."""
    connection.executemany(
        "INSERT INTO geldort_counter VALUES (?, ?, ?)",
        [(*parts, number) for parts, number in config.geldort_counters.items()],
    )
    connection.executemany(
        "INSERT INTO transaction_counter VALUES (?, ?, ?)",
        [(*month, number) for month, number in config.transaction_counters.items()],
    )
    connection.executemany(
        "INSERT INTO topf_transfer_counter VALUES (?, ?, ?, ?)",
        [(*key, number) for key, number in config.topf_transfer_counters.items()],
    )
    connection.executemany(
        "INSERT INTO topf_name VALUES (?)",
        [(name,) for name in sorted(config.topf_names)],
    )


def load_config(connection: sqlite3.Connection) -> UserConfig:
    """Read all counters and Topf names into a UserConfig."""
    geldort_counters = {
        (first_part, second_part): number
        for first_part, second_part, number in connection.execute(
            "SELECT first_part, second_part, number FROM geldort_counter"
        )
    }
    transaction_counters = {
        (year, month): number
        for year, month, number in connection.execute(
            "SELECT year, month, number FROM transaction_counter"
        )
    }
    topf_transfer_counters = {
        (year, month, topf_name): number
        for year, month, topf_name, number in connection.execute(
            "SELECT year, month, topf_name, number FROM topf_transfer_counter"
        )
    }
    topf_names = {name for (name,) in connection.execute("SELECT name FROM topf_name")}
    return UserConfig.restore(
        geldort_counters, transaction_counters, topf_transfer_counters, topf_names
    )


def save_geldort(connection: sqlite3.Connection, geldort: Geldort) -> None:
    """Write one Geldort with its kind, value and status."""
    bank = geldort.bank if isinstance(geldort, Bankkonto) else None
    kontoart = geldort.kontoart.value if isinstance(geldort, Bankkonto) else None
    connection.execute(
        "INSERT INTO geldort VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            geldort.identifier,
            get_geldort_kind(geldort),
            geldort.name,
            bank,
            kontoart,
            *get_value_columns(geldort.get_actual_value()),
            geldort.status.value,
        ),
    )


def get_geldort_kind(geldort: Geldort) -> str:
    """Return the stored kind of a Geldort, so it can be rebuilt as the same class."""
    kind = GUTSCHEINE_KIND
    if isinstance(geldort, Bankkonto):
        kind = BANKKONTO_KIND
    elif isinstance(geldort, Bargeld):
        kind = BARGELD_KIND
    return kind


def load_geldorte(connection: sqlite3.Connection) -> tuple[Geldort, ...]:
    """Read all Geldorte in the order they were saved."""
    rows = connection.execute(
        "SELECT identifier, kind, name, bank, kontoart, actual_value, currency, "
        "status FROM geldort ORDER BY rowid"
    )
    return tuple(restore_geldort(row) for row in rows)


def restore_geldort(row: tuple[str, str, str, str, str, str, str, str]) -> Geldort:
    """Rebuild one Geldort as the class its kind names."""
    identifier, kind, name, bank, kontoart, number, currency, status = row
    value = restore_value(number, currency)
    geldort_status = GeldortStatus(status)
    geldort: Geldort
    if kind == BANKKONTO_KIND:
        geldort = Bankkonto.restore(
            name, bank, Kontoart(kontoart), identifier, value, geldort_status
        )
    elif kind == BARGELD_KIND:
        geldort = Bargeld.restore(name, identifier, value, geldort_status)
    else:
        geldort = Gutscheine.restore(name, identifier, value, geldort_status)
    return geldort


def save_topf(connection: sqlite3.Connection, topf: Topf) -> None:
    """Write one Topf with its renames and its values per Geldort."""
    connection.execute(
        "INSERT INTO topf VALUES (?, ?, ?)",
        (topf.first_name, topf.main_geldort.identifier, topf.status.value),
    )
    connection.executemany(
        "INSERT INTO topf_rename VALUES (?, ?, ?, ?)",
        [
            (topf.first_name, month.year, month.number, name)
            for month, name in topf.renames
        ],
    )
    connection.executemany(
        "INSERT INTO topf_geldort_value VALUES (?, ?, ?, ?)",
        [
            (topf.first_name, identifier, *get_value_columns(value))
            for identifier, value in topf.geldort_values.items()
        ],
    )


def load_toepfe(
    connection: sqlite3.Connection, geldorte_by_identifier: dict[str, Geldort]
) -> tuple[Topf, ...]:
    """Read all Töpfe in the order they were saved."""
    rows = connection.execute(
        "SELECT first_name, main_geldort, status FROM topf ORDER BY rowid"
    ).fetchall()
    return tuple(
        Topf.restore(
            first_name,
            load_renames(connection, first_name),
            geldorte_by_identifier[main_geldort],
            load_geldort_values(connection, first_name),
            TopfStatus(status),
        )
        for first_name, main_geldort, status in rows
    )


def load_renames(
    connection: sqlite3.Connection, first_name: str
) -> tuple[tuple[Month, str], ...]:
    """Read the renames of one Topf, oldest first."""
    rows = connection.execute(
        "SELECT valid_from_year, valid_from_month, name FROM topf_rename "
        "WHERE topf = ? ORDER BY valid_from_year, valid_from_month",
        (first_name,),
    )
    return tuple((Month(year, number), name) for year, number, name in rows)


def load_geldort_values(
    connection: sqlite3.Connection, first_name: str
) -> dict[str, Value]:
    """Read the values of one Topf per Geldort identifier."""
    rows = connection.execute(
        "SELECT geldort, value, currency FROM topf_geldort_value WHERE topf = ?",
        (first_name,),
    )
    return {
        identifier: restore_value(number, currency)
        for identifier, number, currency in rows
    }


def save_real_transaction(
    connection: sqlite3.Connection, transaction: RealTransaction
) -> None:
    """Write one RealTransaction; mark and Topf may be missing."""
    mark = transaction.get_mark()
    topf = transaction.topf
    connection.execute(
        "INSERT INTO real_transaction VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            transaction.identifier,
            *get_value_columns(transaction.value),
            transaction.transaction_date.isoformat(),
            transaction.geldort.identifier,
            transaction.statement_text,
            mark.value if mark is not None else None,
            topf.first_name if topf is not None else None,
        ),
    )


def load_real_transactions(
    connection: sqlite3.Connection,
    geldorte_by_identifier: dict[str, Geldort],
    toepfe_by_first_name: dict[str, Topf],
) -> tuple[RealTransaction, ...]:
    """Read all RealTransactions in the order they took effect."""
    rows = connection.execute(
        "SELECT identifier, value, currency, transaction_date, geldort, "
        "statement_text, mark, topf FROM real_transaction ORDER BY rowid"
    )
    return tuple(
        RealTransaction.restore(
            identifier,
            restore_value(number, currency),
            date.fromisoformat(transaction_date),
            geldorte_by_identifier[geldort],
            statement_text,
            TransactionMark(mark) if mark is not None else None,
            toepfe_by_first_name[topf] if topf is not None else None,
        )
        for (
            identifier,
            number,
            currency,
            transaction_date,
            geldort,
            statement_text,
            mark,
            topf,
        ) in rows
    )


def save_topf_transfer(connection: sqlite3.Connection, transfer: TopfTransfer) -> None:
    """Write one TopfTransfer; split_of is missing for a plain transfer."""
    split_of = transfer.split_of
    connection.execute(
        "INSERT INTO topf_transfer VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            transfer.identifier,
            *get_value_columns(transfer.value),
            transfer.transaction_date.isoformat(),
            transfer.source.first_name,
            transfer.target.first_name,
            transfer.geldort.identifier,
            split_of.identifier if split_of is not None else None,
        ),
    )


def load_topf_transfers(
    connection: sqlite3.Connection,
    geldorte_by_identifier: dict[str, Geldort],
    toepfe_by_first_name: dict[str, Topf],
    transactions_by_identifier: dict[str, RealTransaction],
) -> tuple[TopfTransfer, ...]:
    """Read all TopfTransfers in the order they took effect."""
    rows = connection.execute(
        "SELECT identifier, value, currency, transaction_date, source, target, "
        "geldort, split_of FROM topf_transfer ORDER BY rowid"
    )
    return tuple(
        TopfTransfer.restore(
            identifier,
            restore_value(number, currency),
            date.fromisoformat(transaction_date),
            toepfe_by_first_name[source],
            toepfe_by_first_name[target],
            geldorte_by_identifier[geldort],
            transactions_by_identifier[split_of] if split_of is not None else None,
        )
        for (
            identifier,
            number,
            currency,
            transaction_date,
            source,
            target,
            geldort,
            split_of,
        ) in rows
    )


def save_salary_plan(connection: sqlite3.Connection, plan: SalaryPlan) -> None:
    """Write one SalaryPlan with its parts and their items, keeping their order."""
    month = (plan.valid_from.year, plan.valid_from.number)
    salary = plan.salary
    connection.execute(
        "INSERT INTO salary_plan VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            *month,
            *get_value_columns(salary.value),
            salary.geldort.identifier,
            salary.topf.first_name,
            plan.remainder_topf.first_name,
        ),
    )
    for part_position, part in enumerate(plan.allocation):
        connection.execute(
            "INSERT INTO salary_part VALUES (?, ?, ?, ?, ?)",
            (*month, part_position, part.topf.first_name, part.geldort.identifier),
        )
        connection.executemany(
            "INSERT INTO salary_part_item VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    *month,
                    part_position,
                    position,
                    item.name,
                    *get_value_columns(item.value),
                )
                for position, item in enumerate(part.items)
            ],
        )


def load_salary_plans(
    connection: sqlite3.Connection,
    geldorte_by_identifier: dict[str, Geldort],
    toepfe_by_first_name: dict[str, Topf],
) -> tuple[SalaryPlan, ...]:
    """Read all SalaryPlans in the order they were added.

    They are created as usual, so a stored allocation that exceeds its salary
    is rejected with the usual error.
    """
    rows = connection.execute(
        "SELECT valid_from_year, valid_from_month, salary_value, currency, "
        "salary_geldort, salary_topf, remainder_topf FROM salary_plan ORDER BY rowid"
    ).fetchall()
    return tuple(
        SalaryPlan(
            Salary(
                restore_value(number, currency),
                geldorte_by_identifier[salary_geldort],
                toepfe_by_first_name[salary_topf],
            ),
            toepfe_by_first_name[remainder_topf],
            Month(year, month_number),
            load_salary_parts(
                connection,
                Month(year, month_number),
                geldorte_by_identifier,
                toepfe_by_first_name,
            ),
        )
        for (
            year,
            month_number,
            number,
            currency,
            salary_geldort,
            salary_topf,
            remainder_topf,
        ) in rows
    )


def load_salary_parts(
    connection: sqlite3.Connection,
    valid_from: Month,
    geldorte_by_identifier: dict[str, Geldort],
    toepfe_by_first_name: dict[str, Topf],
) -> tuple[SalaryPart, ...]:
    """Read the parts of the SalaryPlan that starts in this month, in order."""
    rows = connection.execute(
        "SELECT position, topf, geldort FROM salary_part "
        "WHERE valid_from_year = ? AND valid_from_month = ? ORDER BY position",
        (valid_from.year, valid_from.number),
    ).fetchall()
    return tuple(
        SalaryPart(
            toepfe_by_first_name[topf],
            geldorte_by_identifier[geldort],
            load_salary_part_items(connection, valid_from, position),
        )
        for position, topf, geldort in rows
    )


def load_salary_part_items(
    connection: sqlite3.Connection, valid_from: Month, part_position: int
) -> tuple[SalaryPartItem, ...]:
    """Read the items of one SalaryPart, in order."""
    rows = connection.execute(
        "SELECT name, value, currency FROM salary_part_item "
        "WHERE valid_from_year = ? AND valid_from_month = ? AND part_position = ? "
        "ORDER BY position",
        (valid_from.year, valid_from.number, part_position),
    )
    return tuple(
        SalaryPartItem(name, restore_value(number, currency))
        for name, number, currency in rows
    )


def save_unconfirmed_auszug(connection: sqlite3.Connection, auszug: Auszug) -> None:
    """Write one unconfirmed Auszug with its lines and their parts, in order.

    The split is written as it is, even if it is incomplete or wrong: it is
    only checked when the Auszug is confirmed.
    """
    geldort = auszug.geldort.identifier
    start_number, currency = get_value_columns(auszug.start_value)
    connection.execute(
        "INSERT INTO unconfirmed_auszug VALUES (?, ?, ?, ?)",
        (geldort, start_number, str(auszug.end_value.number), currency),
    )
    for entry_position, entry in enumerate(auszug.entries):
        mark = entry.get_mark()
        connection.execute(
            "INSERT INTO unconfirmed_auszug_entry VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                geldort,
                entry_position,
                *get_value_columns(entry.value),
                entry.transaction_date.isoformat(),
                entry.statement_text,
                mark.value if mark is not None else None,
            ),
        )
        connection.executemany(
            "INSERT INTO unconfirmed_auszug_entry_part VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    geldort,
                    entry_position,
                    position,
                    part.topf.first_name,
                    *get_value_columns(part.value),
                )
                for position, part in enumerate(entry.parts)
            ],
        )


def load_unconfirmed_auszuege(
    connection: sqlite3.Connection,
    geldorte_by_identifier: dict[str, Geldort],
    toepfe_by_first_name: dict[str, Topf],
) -> tuple[Auszug, ...]:
    """Read all unconfirmed Auszüge in the order they were added.

    They are created as usual, so an Auszug whose lines do not lead from its
    start to its end value is rejected with the usual error.
    """
    rows = connection.execute(
        "SELECT geldort, start_value, end_value, currency FROM unconfirmed_auszug "
        "ORDER BY rowid"
    ).fetchall()
    return tuple(
        Auszug(
            geldorte_by_identifier[geldort],
            restore_value(start_number, currency),
            restore_value(end_number, currency),
            load_unconfirmed_entries(connection, geldort, toepfe_by_first_name),
        )
        for geldort, start_number, end_number, currency in rows
    )


def load_unconfirmed_entries(
    connection: sqlite3.Connection,
    geldort: str,
    toepfe_by_first_name: dict[str, Topf],
) -> tuple[AuszugEntry, ...]:
    """Read the lines of the unconfirmed Auszug of this Geldort, in order."""
    rows = connection.execute(
        "SELECT position, value, currency, transaction_date, statement_text, mark "
        "FROM unconfirmed_auszug_entry WHERE geldort = ? ORDER BY position",
        (geldort,),
    ).fetchall()
    return tuple(
        AuszugEntry(
            restore_value(number, currency),
            date.fromisoformat(transaction_date),
            statement_text,
            TransactionMark(mark) if mark is not None else None,
            load_unconfirmed_parts(connection, geldort, position, toepfe_by_first_name),
        )
        for position, number, currency, transaction_date, statement_text, mark in rows
    )


def load_unconfirmed_parts(
    connection: sqlite3.Connection,
    geldort: str,
    entry_position: int,
    toepfe_by_first_name: dict[str, Topf],
) -> tuple[EntryPart, ...]:
    """Read the split of one line into Töpfe, in order."""
    rows = connection.execute(
        "SELECT topf, value, currency FROM unconfirmed_auszug_entry_part "
        "WHERE geldort = ? AND entry_position = ? ORDER BY position",
        (geldort, entry_position),
    )
    return tuple(
        EntryPart(toepfe_by_first_name[topf], restore_value(number, currency))
        for topf, number, currency in rows
    )
