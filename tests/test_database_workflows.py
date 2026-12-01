import sqlite3
import pytest

from shared_pockets.loans import (
    add_loan,
    create_loan,
    close_fully_repaid_loans,
)

from shared_pockets.repayments import fetch_outstanding_loans

@pytest.fixture
def member(db):
    """Create and return a member's database ID."""
    cursor = db.execute(
        """
        INSERT INTO members (member_id, name, date_joined)
        VALUES (?, ?, ?)
        """,
        ("M001", "Alice", "2026-01-01"),
    )
    db.commit()

    return cursor.lastrowid


# --------------------------------------------------
# FIFO ordering
# --------------------------------------------------

def test_get_outstanding_loans_returns_oldest_first(db, member):
    older_loan_id = create_loan(
        db, member, "member", 500, "2026-01-01"
    )

    newer_loan_id = create_loan(
        db, member, "member", 300, "2026-01-05"
    )

    db.commit()

    loans = fetch_outstanding_loans(
        db, "members", "member", "M001"
    )

    assert [loan["loan_id"] for loan in loans] == [
        older_loan_id,
        newer_loan_id,
    ]

    assert [loan["date"] for loan in loans] == [
        "2026-01-01",
        "2026-01-05",
    ]


def test_get_outstanding_loans_uses_loan_id_as_tiebreaker(db, member):
    first_loan_id = create_loan(
        db, member, "member", 500, "2026-01-01"
    )

    second_loan_id = create_loan(
        db, member, "member", 300, "2026-01-01"
    )

    db.commit()

    loans = fetch_outstanding_loans(
        db, "members", "member", "M001"
    )

    assert [loan["loan_id"] for loan in loans] == [
        first_loan_id,
        second_loan_id,
    ]


# --------------------------------------------------
# Loan status
# --------------------------------------------------

def test_loan_closes_after_multiple_partial_repayments(db, member):
    loan_id = create_loan(
        db, member, "member", 300, "2026-01-01"
    )

    loan_db_id = db.execute(
        "SELECT id FROM loans WHERE loan_id = ?",
        (loan_id,),
    ).fetchone()["id"]

    # Record three separate repayments against the same loan.
    for index, repayment_amount in enumerate((100, 100, 100), start=1):
        cursor = db.execute(
            """
            INSERT INTO repayments (repayment_id, amount, date)
            VALUES (?, ?, ?)
            """,
            (
                f"R{index:03}",
                repayment_amount,
                "2026-01-10",
            ),
        )

        db.execute(
            """
            INSERT INTO repayment_allocations
                (repayment_id, loan_id, amount)
            VALUES (?, ?, ?)
            """,
            (cursor.lastrowid, loan_db_id, repayment_amount),
        )

        close_fully_repaid_loans(db)

        status = db.execute(
            "SELECT status FROM loans WHERE id = ?",
            (loan_db_id,),
        ).fetchone()["status"]

        if index < 3:
            assert status == "open"
        else:
            assert status == "closed"


# --------------------------------------------------
# New external borrower rollback
# --------------------------------------------------

def test_new_external_borrower_is_rolled_back_if_loan_creation_fails(
    db, monkeypatch
):
    """A failed loan creation must not leave an orphan borrower."""

    inputs = iter([
        "2",       # Select external borrower
        "1",       # Select new external borrower
        "Alice",   # Enter borrower name
        "100",     # Enter loan amount
        "1",       # Confirm loan
        "3",       # Exit add-loan workflow after failure
    ])

    monkeypatch.setattr("builtins.input", lambda *args: next(inputs))

    # Track whether the simulated failure was triggered
    failure_called = False

    def fail_create_loan(*args, **kwargs):
        nonlocal failure_called
        failure_called = True
        raise sqlite3.IntegrityError("Deliberate test failure")

    monkeypatch.setattr("shared_pockets.loans.create_loan", fail_create_loan)

    add_loan(db)

    # Confirm that the loan creation failure was triggered
    assert failure_called is True

    # Confirm that the borrower was rolled back
    borrower_count = db.execute(
        "SELECT COUNT(*) FROM borrowers"
    ).fetchone()[0]

    # Confirm that no loan was created
    loan_count = db.execute(
        "SELECT COUNT(*) FROM loans"
    ).fetchone()[0]

    assert borrower_count == 0
    assert loan_count == 0
