import pytest, sqlite3

from unittest.mock import patch

from shared_pockets.loans import (
    validate_loan_amount,
    add_loan,
    create_loan,
    close_fully_repaid_loans,
)

# --------------------------------------------------
# VALIDATE LOAN AMOUNT
# --------------------------------------------------
@pytest.mark.parametrize(
    "amount, expected",
    [
        # Accepted amounts
        ("10", 10.0),
        ("10.5", 10.5),
        ("10.50", 10.50),
        ("0.50", 0.50),
        pytest.param(
            "R10", 10.0,
            marks=pytest.mark.xfail(
                strict=True,
                reason="M1: Loan validator does not accept R-prefixed amounts"
            )
        ),
        pytest.param(
            "r10", 10.0,
            marks=pytest.mark.xfail(
                strict=True,
                reason="M1: Loan validator does not accept R-prefixed amounts"
            )
        ),
        pytest.param(
            "R 10.50", 10.50,
            marks=pytest.mark.xfail(
                strict=True,
                reason="M1: Loan validator does not accept R-prefixed amounts"
            )
        ),
        (" 10 ", 10.0),

        # Rejected amounts
        ("", None),
        (" ", None),
        ("abc", None),
        ("0", None),
        ("0.00", None),
        ("-5", None),

        pytest.param("+100", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Loan validator accepts explicit plus signs"
        )),
        pytest.param("1_000", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Loan validator accepts underscores"
        )),
        pytest.param("1e3", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Loan validator accepts scientific notation"
        )),
        pytest.param("1E3", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Loan validator accepts scientific notation"
        )),
        pytest.param("nan", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Loan validator accepts NaN"
        )),
        pytest.param("inf", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Loan validator accepts infinity"
        )),
        pytest.param(".5", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Loan validator accepts amounts without leading zero"
        )),
        pytest.param("5.", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Loan validator accepts amounts without decimal digits"
        )),
        ("1,000", None),
        ("1 000", None),
        ("100,50", None),
        pytest.param("0.001", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Loan validator accepts more than two decimal places"
        )),
        pytest.param("10.005", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Loan validator accepts more than two decimal places"
        )),
        ("R-10", None),
        ("10R", None),
        ("RR10", None),
    ],
)
def test_validate_loan_amount_format(amount, expected):
    if expected is None:
        with pytest.raises(ValueError):
            validate_loan_amount(amount)
    else:
        assert validate_loan_amount(amount) == expected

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

@pytest.mark.xfail(
    strict=True,
    reason="M1: Floating-point residue prevents fully repaid loans from closing"
)
def test_loan_closes_after_decimal_repayments(db, member):
    loan_id = create_loan(
        db, member, "member", 0.30, "2026-01-01"
    )

    loan_db_id = db.execute(
        "SELECT id FROM loans WHERE loan_id = ?",
        (loan_id,),
    ).fetchone()["id"]

    for index, repayment_amount in enumerate((0.10, 0.20), start=1):
        cursor = db.execute(
            """
            INSERT INTO repayments (repayment_id, amount, date)
            VALUES (?, ?, ?)
            """,
            (f"R{index:03}", repayment_amount, "2026-01-10"),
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

    assert status == "closed"

# --------------------------------------------------
# New external borrower rollback
# --------------------------------------------------
def test_new_external_borrower_is_rolled_back_if_loan_creation_fails(db):
    """A failed loan creation must not leave an orphan borrower."""

    inputs = [
        "2",       # Select external borrower
        "1",       # Select new external borrower
        "Alice",   # Enter borrower name
        "100",     # Enter loan amount
        "1",       # Confirm loan
        "3",       # Exit add-loan workflow after failure
    ]

    failure_called = False

    def fail_create_loan(*args, **kwargs):
        nonlocal failure_called
        failure_called = True
        raise sqlite3.IntegrityError("Deliberate test failure")

    with patch("builtins.input", side_effect=inputs):
        with patch(
            "shared_pockets.loans.create_loan",
            side_effect=fail_create_loan
        ):
            add_loan(db)

    assert failure_called is True

    borrower_count = db.execute(
        "SELECT COUNT(*) FROM borrowers"
    ).fetchone()[0]

    loan_count = db.execute(
        "SELECT COUNT(*) FROM loans"
    ).fetchone()[0]

    assert borrower_count == 0
    assert loan_count == 0