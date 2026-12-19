import sqlite3
import warnings
from unittest.mock import patch

import pytest

from shared_pockets.db import connect, create_tables
from shared_pockets.repayments import fetch_outstanding_loans
from shared_pockets.seed import main, seed
from shared_pockets.settlements import display_settlements

@pytest.fixture
def seeded(db):
    seed(db)
    return db

def scalar(db, sql, params=()):
    return db.execute(sql, params).fetchone()[0]

def table_count(path, table):
    conn = sqlite3.connect(path)

    try:
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        conn.close()

# --------------------------------------------------
# The data itself
# --------------------------------------------------
def test_seed_creates_the_expected_rows(seeded):
    expected = {
        "members": 4,
        "contributions": 6,
        "borrowers": 4,
        "loans": 8,
        "repayments": 6,
        "repayment_allocations": 8,
    }

    actual = {
        table: scalar(seeded, f"SELECT COUNT(*) FROM {table}")
        for table in expected
    }

    assert actual == expected

def test_available_pool_matches_the_documented_figures(seeded):
    contributions = scalar(seeded, "SELECT SUM(amount_cents) FROM contributions")
    loans = scalar(seeded, "SELECT SUM(amount_cents) FROM loans")
    repayments = scalar(seeded, "SELECT SUM(amount_cents) FROM repayments")

    assert (contributions, loans, repayments) == (405000, 490000, 310000)
    assert contributions - loans + repayments == 225000

def test_loan_statuses_tell_the_whole_story(seeded):
    rows = seeded.execute("""
        SELECT COALESCE(members.name, borrowers.name), loans.amount_cents, loans.status
        FROM loans
        LEFT JOIN members ON loans.member_id = members.id
        LEFT JOIN borrowers ON loans.borrower_id = borrowers.id
        ORDER BY loans.id
    """).fetchall()

    assert [tuple(row) for row in rows] == [
        ("Mellow", 80000, "closed"),     # repaid in full
        ("Dice", 90000, "open"),         # R800 still owed
        ("Mado", 100000, "closed"),      # cleared first by FIFO
        ("Zaza", 60000, "closed"),       # two partial repayments
        ("Mado", 50000, "open"),         # R300 still owed
        ("Bende", 60000, "open"),        # never repaid
        ("Kunta", 30000, "closed"),      # lower loan id wins the same-date tie
        ("Kunta", 20000, "open"),        # R100 still owed
    ]

@pytest.mark.parametrize(
    "name, expected",
    [
        ("Mado", [(50000, 30000)]),        # FIFO: the older loan was cleared first
        ("Mellow", []),                    # fully repaid, so not listed
        ("Bende", [(60000, 60000)]),       # nothing repaid
        ("Kunta", [(20000, 10000)]),       # same-date tie-break
    ],
)
def test_outstanding_loans_after_fifo_allocation(seeded, name, expected):
    borrower_id = scalar(
        seeded, "SELECT borrower_id FROM borrowers WHERE name = ?", (name,)
    )

    loans = fetch_outstanding_loans(seeded, "borrowers", "borrower", borrower_id)

    assert [(loan["original"], loan["outstanding"]) for loan in loans] == expected

def test_one_repayment_can_span_two_loans(seeded):
    rows = seeded.execute("""
        SELECT loans.amount_cents, repayment_allocations.amount_cents
        FROM repayment_allocations
        JOIN repayments ON repayment_allocations.repayment_id = repayments.id
        JOIN loans ON repayment_allocations.loan_id = loans.id
        WHERE repayments.amount_cents = 120000
        ORDER BY loans.id
    """).fetchall()

    assert [tuple(row) for row in rows] == [(100000, 100000), (50000, 20000)]

def test_display_settlements_matches_the_documented_figures(seeded, capsys):
    """Characterisation test: delete or update it when display_settlements is split."""
    display_settlements(seeded)

    lines = capsys.readouterr().out.splitlines()
    figures = {
        line.split()[1]: line.split()[2:]
        for line in lines
        if line.startswith("M0")
    }

    assert figures == {
        # contributions, loans, repayments, outstanding, settlement, debt
        "Alice": ["R1,750.00", "R0.00", "R0.00", "R0.00", "R1,750.00", "R0.00"],
        "Zaza": ["R2,000.00", "R600.00", "R600.00", "R0.00", "R2,000.00", "R0.00"],
        "Dice": ["R300.00", "R900.00", "R100.00", "R800.00", "R0.00", "R500.00"],
        "Tswaks": ["R0.00", "R0.00", "R0.00", "R0.00", "R0.00", "R0.00"],
    }

def test_seed_is_deterministic(db):
    other = connect(":memory:")

    try:
        create_tables(other)
        seed(db)
        seed(other)

        assert list(db.iterdump()) == list(other.iterdump())
    finally:
        other.close()

def test_seed_triggers_no_deprecation_warnings(db):
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        seed(db)

# --------------------------------------------------
# The command line and its safety guard
# --------------------------------------------------
def test_main_builds_a_new_database(tmp_path):
    target = tmp_path / "dev.db"

    assert main(["--db", str(target)]) == 0

    assert table_count(target, "members") == 4
    assert not (tmp_path / "dev.db.tmp").exists()

def test_main_refuses_to_replace_without_reset(tmp_path):
    target = tmp_path / "dev.db"
    target.write_text("precious")

    assert main(["--db", str(target)]) == 1

    assert target.read_text() == "precious"

def test_main_reset_can_be_cancelled(tmp_path):
    target = tmp_path / "dev.db"
    target.write_text("precious")

    with patch("builtins.input", return_value="no"):
        assert main(["--db", str(target), "--reset"]) == 1

    assert target.read_text() == "precious"

def test_main_reset_replaces_after_confirmation(tmp_path):
    target = tmp_path / "dev.db"
    target.write_text("old")

    with patch("builtins.input", return_value="reset"):
        assert main(["--db", str(target), "--reset"]) == 0

    assert table_count(target, "members") == 4

def test_main_reset_with_yes_does_not_prompt(tmp_path):
    target = tmp_path / "dev.db"
    target.write_text("old")

    with patch("builtins.input", side_effect=AssertionError("should not prompt")):
        assert main(["--db", str(target), "--reset", "--yes"]) == 0

    assert table_count(target, "members") == 4

def test_confirmation_shows_what_is_about_to_be_replaced(tmp_path, capsys):
    target = tmp_path / "dev.db"
    main(["--db", str(target)])
    capsys.readouterr()

    with patch("builtins.input", return_value="no"):
        main(["--db", str(target), "--reset"])

    assert "4 members, 8 loans, 6 repayments" in capsys.readouterr().out

def test_failed_build_leaves_the_existing_database_untouched(tmp_path):
    target = tmp_path / "dev.db"
    target.write_text("precious")

    with patch("shared_pockets.seed.seed", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError):
            main(["--db", str(target), "--reset", "--yes"])

    assert target.read_text() == "precious"
    assert not (tmp_path / "dev.db.tmp").exists()

def test_seed_stores_monetary_amounts_as_integers(seeded):
    for table in (
        "contributions",
        "loans",
        "repayments",
        "repayment_allocations",
    ):
        types = [
                    row[0]
                    for row in seeded.execute(
                        f"SELECT DISTINCT typeof(amount_cents) FROM {table}"
                    ).fetchall()
                ]

        assert types == ["integer"], table