# shared-pockets

A Python application for managing flexible stokvel contributions, loans, repayments, and year-end member settlements.

[![CI Build and Test](https://github.com/Oratile-KO/shared-pockets/actions/workflows/ci-pipeline.yml/badge.svg?branch=main)](https://github.com/Oratile-KO/shared-pockets/actions/workflows/ci-pipeline.yml)

## About

This project is being developed as a practical Python learning project based on a real-world family stokvel.

The stokvel allows members to contribute flexible amounts without a fixed monthly contribution requirement. Members can contribute different amounts and may skip contributions.

The group allows both members and external borrowers to borrow money from the collective pool.

The project focuses on building a practical financial management system while learning Python, SQLite, database design, and software development practices.

## Current Features

* Member management
* Flexible contribution tracking
* Member and group contribution totals
* SQLite database persistence
* Member loans
* External borrower management
* Loan tracking
* Loan repayments
* FIFO loan repayment allocation
* Loan status tracking
* Repayment history
* Repayment allocation history
* Settlement preview
* Year-end settlement business rules
* Automated testing (pytest)

## Getting Started

### Requirements

* Python 3.13 or newer

### Setup

From the project root:

```
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows (PowerShell)
source .venv/bin/activate         # macOS / Linux
pip install -e ".[dev]"
```

### Run the application

```
python -m shared_pockets
```

On first launch the database file is created automatically.

### Run the tests

```
pytest
```

Each test runs against its own fresh in-memory database, so tests never touch `shared_pockets.db`.

## Project Structure

```
shared_pockets/
    __main__.py       Entry point and main menu
    config.py         Borrower type configuration
    db.py             Connection setup, table creation, ID generation
    ui.py             Shared prompt and menu helpers
    members.py        Member management
    contributions.py  Contributions and totals
    loans.py          Loans and external borrowers
    repayments.py     Repayments and FIFO allocation
    settlements.py    Settlement preview
    seed.py           Fictional Shared Pockets data
tests/
    conftest.py       Shared fixtures (database, member)
    test_*.py         One test file per module
docs/
    DECISIONS.md      Design decisions and their reasons
```

The code in each module is gradually being organised into three kinds of function: database access, pure calculations, and prompts/display. This keeps the business logic reusable when the command-line interface is later replaced by a web interface.

Known issues and planned work are tracked in the GitHub Issues for this repository.

## Settlement Model

Shared Pockets separates the theoretical value of the stokvel from the money currently available in the pool.

### Theoretical Pool

The theoretical pool represents the total amount contributed by members.

```
Theoretical Pool = Total Contributions
```

### Currently Available Pool

The currently available pool represents contribution money that is currently available after accounting for loans and repayments.

```
Available Pool = Total Contributions
                 - Total Loans
                 + Total Repayments
```

Expenses and other withdrawals may be incorporated into this calculation in the future.

### Member Theoretical Entitlement

A member's theoretical entitlement is based on their contributions and outstanding member loans.

```
Outstanding Member Loan =
    Total Member Loans
    - Repayments Allocated to Member Loans

Theoretical Member Entitlement =
    Member Contributions
    - Outstanding Member Loan
```

A member cannot receive a negative settlement. If their outstanding loan is greater than their contribution entitlement, their settlement is R0 and the remaining amount remains an outstanding debt.

### Year-End Distribution

At year-end, the available pool is compared with the total theoretical member entitlements.

If enough money is available, members can receive their full theoretical entitlements.

If there is a shortfall, the group may choose between:

* Manual distribution based on an agreement between members
* Deferred distribution until additional money is recovered
* Proportional distribution based on each member's theoretical entitlement

The application is designed to record and support these decisions rather than automatically deciding how the family should distribute a shortfall.

## Business Rules

* Contributions are flexible; there is no fixed monthly contribution requirement.
* Members may skip contributions.
* A member's entitlement begins from their joining date.
* Member loans can reduce their year-end entitlement if they remain unpaid.
* External borrower loans do not directly reduce member entitlements, but unpaid external loans reduce the currently available pool.
* Loan repayments are allocated using FIFO (oldest outstanding loan first).
* Historical loans and repayment records are retained for auditability.
* External borrowers can have multiple loans.
* A borrower who later becomes a member retains their historical external borrower records.
* A member or external borrower can have outstanding debt after year-end.
* Settlement and distribution decisions should remain traceable to the underlying financial records.
* Bank charges on a loan are the borrower's responsibility and are recorded as separate fee records linked to that loan.

## Database Location

* The application stores its SQLite database (`shared_pockets.db`) in the project root directory.
* The path is resolved relative to the application's source files, so launching the application from a different working directory does not create a separate database.
* The database file is created on first run and is excluded from version control.
* The location is currently fixed and is not configurable through an environment variable.
* Because the path is based on the source files, the application is intended to be run from a project checkout (editable install), not from a regular installed package.

## Roadmap

Current focus: refactoring in small slices, each ending with a feature the family can use.

1. **Foundations:** consistent money and date handling, corrections without deleting records, schema versioning.
2. **Trustworthy numbers:** amounts that never drift.
3. **Audit trail:** reversals instead of edits, backdated entries.
4. **Reconciliation:** loan fees, and a comparison of the app's balance with the bank's.
5. **Settlement:** year-end calculation, shortfall options, recorded decisions.
6. **Parity:** the app matches the family spreadsheet for a full cycle.

Flask web interface, authentication and deployment come after these.

## Project Status

Active development. Current version: v0.4 (housekeeping: tests reorganised, single database fixture, `connect()` helper and `main()` entry point).

## Technologies

Currently:

* Python
* SQLite
* SQL
* pytest

Planned:

* Flask
* HTML/CSS
* Pandas
* Matplotlib
* PostgreSQL

## Development

Rebuild the development database with fictional data (this replaces the
database after asking for confirmation):

```
python -m shared_pockets.seed --reset
```

The scenarios and their expected figures are documented at the top of
`shared_pockets/seed.py` and checked by `tests/test_seed.py`.