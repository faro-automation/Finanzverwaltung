# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Project rules for Claude Code in `CLAUDE.md`
- Development tooling: ruff, mypy (strict), pytest, pre-commit, pip-tools
- CI workflow running all checks on pull requests to `main` and `develop`
- Folder structure with `src/`, `tests/` and git-ignored `data/`
- MIT license
- Domain model in `finance_manager.model`:
  - `UserConfig` for per-user counters and unique Topf names
  - `Currency` and `Value` (signed money value, never `float`), `Month`
  - Geldorte: `Bankkonto` (with `Kontoart`), `Bargeld`, `Gutscheine`, each with a
    unique identifier, an actual value and an active/closed status
  - `Topf` with a main Geldort, values per Geldort, an active/dissolved status and
    renaming from a given month on
  - Transactions: `RealTransaction` (with identifier, statement text, direction,
    Auslage/Rückzahlung mark and assigned Topf) and `TopfTransfer` (with identifier,
    optionally linked to the real transaction it splits, checked to start from
    its Topf and Geldort)
  - `Auslage` with an expected number of Rückzahlungen
  - `SalaryPlan` with `Salary`, remainder Topf, valid-from month and an allocation
    of `SalaryPart`s made of named `SalaryPartItem`s; every change is checked so
    that the allocation never exceeds the salary
- `Management` in `finance_manager.logic`: creates and keeps all Geldorte and
  Töpfe of the user, with its own `UserConfig`
- `is_value_zero()` on `Topf` and `Geldort` to check beforehand whether they can
  be aufgelöst or closed, and `Value.is_zero`
- `Auszug` with `AuszugEntry` lines and their split into Töpfe (`EntryPart`);
  an Auszug whose start value plus lines does not give its end value is rejected
- `Management` keeps unconfirmed Auszüge: `add_auszug` (only if the Geldort is
  at the start value and has no other unconfirmed Auszug), `discard_auszug`,
  `has_unconfirmed_auszug` and `get_unconfirmed_auszuege`
- `Management.confirm_auszug` checks an Auszug and its split into Töpfe, then
  records its transactions and updates the Geldort and the Töpfe
- `Management.close_geldort` closes a Geldort only if no Topf has a value there,
  no Auszug is unconfirmed and it is not the main Geldort of an active Topf
- `Topf.change_main_geldort` sets another main Geldort
- `Management.transfer_between_toepfe` moves money between Töpfe right away;
  the source Topf may become negative
- `Management` keeps all salary plans: `add_salary_plan` (one per starting month),
  `change_salary_plan_start` and `get_salary_plan` for the plan valid in a month
- `Management.split_salary` splits the salary that actually arrived into the
  Töpfe of the `SalaryPlan` valid in the given month; the remainder Topf gets the rest, and nothing is
  split if the money does not cover all parts
- `Database` in `finance_manager.storage` opens or creates the SQLite file and
  refuses files from a newer program version
- `save_management` and `load_management` store the `UserConfig`, all Geldorte
  and all Töpfe in the database and rebuild them with `restore(...)`
- `save_management` and `load_management` also store all real transactions and
  Topf transfers
- `save_management` and `load_management` also store all salary plans with
  their parts and items; `Management.salary_plans` lists them
- `save_management` and `load_management` also store unconfirmed Auszüge with
  their lines and their split into Töpfe, even if it is incomplete

### Changed

- ruff no longer limits the number of function parameters
