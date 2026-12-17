import sqlite3

from unittest.mock import patch

from shared_pockets.ui import retry_until_valid
from shared_pockets.loans import (
    add_loan,
    ask_loan_amount,
    LoanDraft,
    display_loan_draft_summary,
    display_loan_confirmation,
    create_loan,
    view_loans,
    close_fully_repaid_loans,
)

# --------------------------------------------------
# LOAN STATUS
# --------------------------------------------------
def test_loan_closes_after_multiple_partial_repayments(db, member):
    loan_id = create_loan(
        db, member, "member", 30000, "2026-01-01"
    )

    loan_db_id = db.execute(
        "SELECT id FROM loans WHERE loan_id = ?",
        (loan_id,),
    ).fetchone()["id"]

    # Record three separate repayments against the same loan.
    for index, repayment_amount in enumerate((10000, 10000, 10000), start=1):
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

        if index < 3:
            assert status == "open"
        else:
            assert status == "closed"

def test_loan_closes_after_decimal_repayments(db, member):
    loan_id = create_loan(
        db, member, "member", 30, "2026-01-01"
    )

    loan_db_id = db.execute(
        "SELECT id FROM loans WHERE loan_id = ?",
        (loan_id,),
    ).fetchone()["id"]

    for index, repayment_amount in enumerate((10, 20), start=1):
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
# LOAN CREATION AND TRANSACTION HANDLING
# --------------------------------------------------
def test_new_external_borrower_is_rolled_back_if_loan_creation_fails(db):
    """A failed loan creation must not leave an orphan borrower."""

    inputs = [
        "2",
        "1",
        "Alice",
        "100",
        "1",
        "3",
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

# --------------------------------------------------
# LOAN AMOUNT INPUT AND VALIDATION
# --------------------------------------------------
def test_ask_loan_amount_parses_integer_cents(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "R100.50")

    amount = ask_loan_amount("John")

    assert amount == 10050
    assert isinstance(amount, int)

def test_ask_loan_amount_rejects_invalid_then_accepts_valid(monkeypatch):
    inputs = iter(["invalid", "R100.50"])

    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    amount = retry_until_valid(ask_loan_amount, "John")

    assert amount == 10050

def test_loan_draft_stores_integer_amount(monkeypatch, db):
    import shared_pockets.loans as loans

    monkeypatch.setattr(
        loans,
        "BORROWER_CONFIGS",
        {
            1: {
                "singular_name": "member",
                "table_name": "members",
                "borrower_type": "member",
            }
        },
    )

    monkeypatch.setattr(loans, "display_borrowers", lambda *args: None)

    borrower = {
        "db_id": 1,
        "member_id": "M001",
        "name": "John",
    }

    def fake_retry(func, *args):
        if func == loans.ask_borrower_record:
            return borrower
        if func == loans.ask_loan_amount:
            return 100050

    monkeypatch.setattr(loans, "retry_until_valid", fake_retry)

    draft = loans.draft_loan_for_existing_borrower(db, 1)

    assert draft.amount == 100050
    assert isinstance(draft.amount, int)

# --------------------------------------------------
# LOAN DISPLAY AND CURRENCY FORMATTING
# --------------------------------------------------
def test_loan_draft_summary_formats_amount(capsys):
    draft = LoanDraft(
        borrower_type="member",
        name="John",
        amount=100050,
    )

    display_loan_draft_summary(draft)

    captured = capsys.readouterr()

    assert "R1,000.50" in captured.out


def test_loan_confirmation_formats_amount(capsys):
    loan = LoanDraft(
        borrower_type="member",
        name="John",
        amount=100050,
    )

    display_loan_confirmation("L001", loan)

    captured = capsys.readouterr()

    assert "R1,000.50" in captured.out
    assert "L001" in captured.out
    assert "Loan created successfully!" in captured.out


def test_view_loans_formats_amount(db, member, capsys):
    create_loan(
        db,
        member,
        "member",
        100050,
        "2026-01-01",
    )

    view_loans(db)

    captured = capsys.readouterr()

    assert "R1,000.50" in captured.out