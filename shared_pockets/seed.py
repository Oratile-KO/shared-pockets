"""Rebuild a development database from fictional, deterministic seed data.

Run from the project root:

    python -m shared_pockets.seed                  build a new database
    python -m shared_pockets.seed --reset          replace an existing one (asks first)
    python -m shared_pockets.seed --db other.db    build somewhere else

The people and amounts are invented. Dates and amounts are fixed, so the same
command always produces the same database.

All monetary amounts are stored as integers representing cents.
The scenario descriptions below use rand for readability.

Scenarios (the figures are checked by tests/test_seed.py):

    Alice     contributes 1,750 and never borrows.
              -> settlement 1,750
    Zaza      contributes 2,000; borrows 600 and repays it in two parts.
              -> the loan closes, settlement 2,000
    Dice      contributes 300; borrows 900 and repays 100.
              -> owes 800 against 300 contributed: settlement 0, debt 500
    Tswaks      joined but never contributed.
              -> the "no contributions yet" paths
    Mado       borrows 1,000, then 500; one repayment of 1,200 spans both (FIFO).
              -> first loan closed, second has 300 outstanding
    Mellow     borrows 800 and repays it in full.
              -> drops out of the repayment lists
    Bende      borrows 600 and repays nothing.
              -> reduces the available pool
    Kunta      borrows 300 and 200 on the same day, then repays 400.
              -> same-date tie-break: the lower loan id is repaid first

    Contributions R4,050.00
    Loans         R4,900.00
    Repayments    R3,100.00
    Available pool R2,250.00
    Member entitlements  = 1,750 + 2,000 + 0 + 0 = 3,750, so the pool is
                           1,500 short at year end.
"""

import argparse
import os
import sqlite3
from pathlib import Path

from shared_pockets.config import BORROWER_CONFIGS
from shared_pockets.contributions import insert_contribution
from shared_pockets.db import DATABASE_PATH, connect, create_tables
from shared_pockets.loans import create_loan, insert_borrower
from shared_pockets.members import insert_member
from shared_pockets.repayments import (
    allocate_repayment,
    create_repayment,
    fetch_outstanding_loans,
)

MEMBER = BORROWER_CONFIGS[1]
EXTERNAL = BORROWER_CONFIGS[2]

# --------------------------------------------------
# Small helpers: they reuse the app's own functions, so a schema or rule
# change that breaks the app also breaks the seed (which is the point).
# --------------------------------------------------
def public_id(conn, config, db_id):
    """Return the readable ID (for example 'M001') for a row's integer id."""
    query = f"""SELECT {config['singular_name']}_id
                FROM {config['table_name']}
                WHERE id = ?"""

    return conn.execute(query, (db_id,)).fetchone()[0]

def lend_to_member(conn, member_db_id, amount_cents, date_issued):
    return create_loan(conn, member_db_id, MEMBER["borrower_type"], amount_cents, date_issued)

def lend_to_external(conn, borrower_db_id, amount_cents, date_issued):
    return create_loan(conn, borrower_db_id, EXTERNAL["borrower_type"], amount_cents, date_issued)

def repay(conn, config, db_id, amount_cents, date_paid):
    """Record a repayment the way the app does: FIFO over the borrower's open loans."""
    loans = fetch_outstanding_loans(
        conn,
        config["table_name"],
        config["singular_name"],
        public_id(conn, config, db_id),
    )

    allocations = allocate_repayment(amount_cents, loans)

    # allocate_repayment silently drops any excess, so check it here: a seed
    # that records less than it claims would quietly break the figures above.
    allocated_cents = sum(cents for _, cents in allocations)

    if allocated_cents != amount_cents:
        raise ValueError(
            f"Seed error: repaying {amount_cents} but only {allocated_cents} is owed."
        )

    return create_repayment(conn, amount_cents, allocations, date_paid=date_paid)

# --------------------------------------------------
# The data
# --------------------------------------------------

def seed(conn):
    """Fill an empty database (tables already created) with the scenarios above."""

    # People ---------------------------------------------------------------
    alice = insert_member(conn, "Alice", "2026-01-05")
    zaza = insert_member(conn, "Zaza", "2026-01-05")
    dice = insert_member(conn, "Dice", "2026-02-10")
    insert_member(conn, "Tswaks", "2026-03-01")  # never contributes or borrows

    mado = insert_borrower(conn, "Mado")
    mellow = insert_borrower(conn, "Mellow")
    bende = insert_borrower(conn, "Bende")
    kunta = insert_borrower(conn, "Kunta")

    # Contributions (flexible amounts, skipped months) ------------------------
    for date_paid, amount_cents in [
        ("2026-01-31", 50000),
        ("2026-02-28", 50000),
        ("2026-03-31", 75000),
    ]:
        insert_contribution(conn, alice, amount_cents, date_paid)

    for date_paid, amount_cents in [
        ("2026-02-15", 100000),
        ("2026-04-15", 100000),
    ]:
        insert_contribution(conn, zaza, amount_cents, date_paid)

    insert_contribution(conn, dice, 30000, "2026-02-20")

    # Loans and repayments, in date order ------------------------------------
    lend_to_external(conn, mellow, 80000, "2026-02-20")
    lend_to_member(conn, dice, 90000, "2026-03-01")
    lend_to_external(conn, mado, 100000, "2026-03-01")
    lend_to_member(conn, zaza, 60000, "2026-03-10")
    lend_to_external(conn, mado, 50000, "2026-03-15")

    repay(conn, EXTERNAL, mellow, 80000, "2026-03-20")     # Mellow: fully repaid
    repay(conn, MEMBER, zaza, 25000, "2026-03-25")         # Zaza: first part
    repay(conn, EXTERNAL, mado, 120000, "2026-04-01")      # Mado: spans both loans
    repay(conn, MEMBER, dice, 10000, "2026-04-01")         # Dice: R800 still owed

    lend_to_external(conn, bende, 60000, "2026-04-05")     # Bende: never repays

    repay(conn, MEMBER, zaza, 35000, "2026-04-20")         # Zaza: loan closes

    lend_to_external(conn, kunta, 30000, "2026-05-01")     # same day...
    lend_to_external(conn, kunta, 20000, "2026-05-01")     # ...tie-break by loan id
    repay(conn, EXTERNAL, kunta, 40000, "2026-05-20")

    conn.commit()

# --------------------------------------------------
# Command line
# --------------------------------------------------
def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Rebuild the development database with fictional seed data."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DATABASE_PATH,
        help=f"database file to build (default: {DATABASE_PATH})",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="replace the database if it already exists (asks for confirmation)",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="skip the confirmation prompt (for scripts and tests)",
    )

    return parser.parse_args(argv)

def describe_existing(path):
    """Summarise an existing database file for the confirmation prompt."""
    # A plain connection: opening a non-database file only fails at the first
    # query, so the finally block always runs and the file is never left locked
    # (which would stop the replace step on Windows).
    conn = sqlite3.connect(path)

    try:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("members", "loans", "repayments")
        }

    except sqlite3.Error:
        return "not a readable database, or it has none of this app's tables"

    finally:
        conn.close()

    return ", ".join(f"{count} {table}" for table, count in counts.items())

def confirm_reset(path, assume_yes):
    print(f"This will replace: {path}")
    print(f"It currently contains: {describe_existing(path)}")

    if assume_yes:
        return True

    return input("Type 'reset' to continue: ").strip().lower() == "reset"

def build_database(path):
    """Build the seed database next to the target, then swap it into place.

    The existing file is untouched until the new one is complete, so a failed
    build never leaves a half-seeded database behind.
    """
    temp_path = path.with_name(path.name + ".tmp")
    temp_path.unlink(missing_ok=True)

    conn = connect(temp_path)

    try:
        create_tables(conn)
        seed(conn)

    except BaseException:
        conn.close()
        temp_path.unlink(missing_ok=True)
        raise

    conn.close()

    try:
        os.replace(temp_path, path)

    except PermissionError:
        temp_path.unlink(missing_ok=True)
        print(f"Could not replace {path}. Is it open in the app or another program?")
        return 1

    print(f"Built {path}")
    return 0

def main(argv=None):
    args = parse_args(argv)
    path = args.db

    if path.exists():
        if not args.reset:
            print(f"{path} already exists. Run again with --reset to replace it.")
            return 1

        if not confirm_reset(path, args.yes):
            print("Cancelled. Nothing was changed.")
            return 1

    return build_database(path)

if __name__ == "__main__":
    raise SystemExit(main())