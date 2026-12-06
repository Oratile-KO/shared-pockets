import pytest, sqlite3

from datetime import datetime

from unittest.mock import patch

from shared_pockets.loans import create_loan

from shared_pockets.repayments import (
    allocate_repayment,
    ask_repayment_amount,
    create_repayment,
    fetch_borrowers_with_outstanding_loans,
    fetch_outstanding_loans,
)

@pytest.fixture
def two_loans():
    """
    Only loan_id and outstanding are actually read by allocate_repayment;
    the other fields are kept for documentation value and future-proofing.
    """
    return [
        {
            'loan_id': 'L001',
            'original': 300.0,
            'repaid': 0.0,
            'outstanding': 300.0,
            'date': '2026-01-10',
            'db_id': 1,
            'name': 'John Dube',
        },
        {
            'loan_id': 'L002',
            'original': 500.0,
            'repaid': 0.0,
            'outstanding': 500.0,
            'date': '2026-02-15',
            'db_id': 2,
            'name': 'John',
        },
    ]


def test_partial_repayment_across_two_loans(two_loans):
    assert allocate_repayment(400, two_loans) == [
        ("L001", 300.0),
        ("L002", 100.0),
    ]

def test_repayment_does_not_reach_second_loan(two_loans):
    assert allocate_repayment(200, two_loans) == [("L001", 200.0)]

def test_exact_repayment_allocates_oldest_allocation(two_loans):
    assert allocate_repayment(300, two_loans) == [("L001", 300.0)]

def test_repayment_exceeds_total_outstanding(two_loans):
    assert allocate_repayment(1000, two_loans) == [
        ("L001", 300.0),
        ("L002", 500.0),
    ]

def test_no_loans_returns_empty_allocations():
    assert allocate_repayment(400, []) == []

def test_repayment_allocates_across_three_loans():
    loans = [
        {'loan_id': 'L001', 'outstanding': 100.0},
        {'loan_id': 'L002', 'outstanding': 200.0},
        {'loan_id': 'L003', 'outstanding': 500.0},
    ]

    assert allocate_repayment(450, loans) == [
        ("L001", 100.0),
        ("L002", 200.0),
        ("L003", 150.0),
    ]

def test_allocation_follows_supplied_loan_order():
    loans = [
        {'loan_id': 'L002', 'outstanding': 200.0},
        {'loan_id': 'L001', 'outstanding': 100.0},
    ]

    assert allocate_repayment(150, loans) == [("L002", 150)]

def test_valid_payment_amount():
    with patch('builtins.input', return_value="200"):
        assert ask_repayment_amount("John", 500) == 200.0

def test_non_numeric_input_then_valid_repayment():
    with patch('builtins.input', side_effect=["hello", "200"]) as mock_input:
        assert ask_repayment_amount("John", 500) == 200.0

    assert mock_input.call_count == 2

def test_repayment_below_zero_point_one_then_valid_repayment():
    with patch('builtins.input', side_effect=["0.0", "200"]) as mock_input:
        assert ask_repayment_amount("John", 500) == 200.0 #The minimum repayment amount is R0.1

    assert mock_input.call_count == 2

def test_repayment_above_outstanding_balance_then_valid_repayment():
    with patch('builtins.input', side_effect=["600", "400"]) as mock_input:
        assert ask_repayment_amount("John", 500) == 400.0

    assert mock_input.call_count == 2

def test_repayment_equal_to_outstanding_balance():
    with patch('builtins.input', return_value="500"):
        assert ask_repayment_amount("John", 500) == 500.0

def test_repayment_greater_than_zero():
    with patch('builtins.input', return_value="0.10"):
        assert ask_repayment_amount("John", 500) == 0.10

def test_repayment_of_0_50_is_valid():
    with patch('builtins.input', return_value="0.50"):
        assert ask_repayment_amount("John", 500) == 0.50

def test_repayment_of_zero_is_reprompted():
    with patch('builtins.input', side_effect=["0", "200"]) as mock_input:
        assert ask_repayment_amount("John", 500) == 200.0

    assert mock_input.call_count == 2

def test_create_repayment_records_payment_and_allocation(db, member):

    cursor = db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, member_id,
            amount, date_issued, status
        )
        VALUES('L001', 'member', ?, 2000, '2026-08-18', 'open')
    """, (member,))

    member_loan_db_id = cursor.lastrowid

    repayment_amount = 500.0
    allocations = [("L001", 500)]

    repayment_db_id = create_repayment(db, repayment_amount, allocations)

    repayment = db.execute("""
        SELECT id, amount
        FROM repayments
        WHERE id = ?
    """, (repayment_db_id,)).fetchone()

    repayment_allocations = db.execute("""
        SELECT repayment_id, loan_id, amount
        FROM repayment_allocations
        WHERE repayment_id = ?
    """, (repayment_db_id,)).fetchone()

    assert repayment is not None
    assert repayment['amount'] == repayment_amount

    assert repayment_allocations is not None
    assert repayment_allocations['repayment_id'] == repayment_db_id
    assert repayment_allocations['loan_id'] == member_loan_db_id
    assert repayment_allocations['amount'] == repayment_amount

def test_invalid_repayment_rollback(db, member):

    db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, member_id,
            amount, date_issued, status
        )
        VALUES('L001', 'member', ?, 800, '2026-08-18', 'open')
    """, (member,))

    db.commit()

    amount = 250
    allocations = [('L001', None)]

    with pytest.raises(sqlite3.IntegrityError):
        create_repayment(db, amount, allocations)

    repayment = db.execute("""
        SELECT COUNT(*)
        FROM repayments
    """).fetchone()[0]

    repayment_allocations = db.execute("""
        SELECT COUNT(*)
        FROM repayment_allocations
    """).fetchone()[0]

    member_row = db.execute("""
        SELECT name
        FROM members
    """).fetchone()

    loan = db.execute("""
        SELECT loan_id
        FROM loans
    """).fetchone()

    assert repayment == 0
    assert repayment_allocations == 0
    assert member_row['name'] == 'Alice'
    assert loan['loan_id'] == 'L001'

def test_create_payment_rejects_empty_repayment_allocations(db, member):

    db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, member_id,
            amount, date_issued, status
        )
        VALUES('L001', 'member', ?, 800, '2026-08-18', 'open')
    """, (member,))

    db.commit()

    repayment_amount = 270
    repayment_allocations = []

    with pytest.raises(ValueError):
        create_repayment(db, repayment_amount, repayment_allocations)

    repayment_records = db.execute("""
        SELECT COUNT(*)
        FROM repayments
    """).fetchone()[0]

    repayment_allocations_records = db.execute("""
        SELECT COUNT(*)
        FROM repayment_allocations
    """).fetchone()[0]

    assert repayment_records == 0
    assert repayment_allocations_records == 0

def test_member_with_outstanding_loan(db, member):

    db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, member_id,
            amount, date_issued, status
        )
        VALUES('L001', 'member', ?, 4500, '2026-06-18', 'open')
    """, (member,))

    db.commit()

    result = fetch_borrowers_with_outstanding_loans(
        db, 'members', 'member'
    )

    assert len(result) == 1
    assert result[0]["db_id"] == member
    assert result[0]["member_id"] == "M001"
    assert result[0]["name"] == "Alice"

def test_external_borrower_with_outstanding_loan(db):

    cursor = db.execute("""
        INSERT INTO borrowers(borrower_id, name)
        VALUES('B001', 'Kano')
    """)

    borrower_db_id = cursor.lastrowid

    db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, borrower_id,
            amount, date_issued, status
        )
        VALUES('L001', 'external', ?, 4500, '2026-06-18', 'open')
    """, (borrower_db_id,))

    db.commit()

    result = fetch_borrowers_with_outstanding_loans(
        db, 'borrowers', 'borrower'
    )

    assert len(result) == 1
    assert result[0]["db_id"] == borrower_db_id
    assert result[0]["borrower_id"] == "B001"
    assert result[0]["name"] == "Kano"

def test_borrower_with_fully_repaid_loan(db):

    cursor = db.execute("""
        INSERT INTO borrowers(borrower_id, name)
        VALUES('B001', 'Kano')
    """)

    borrower_db_id = cursor.lastrowid

    cursor = db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, borrower_id,
            amount, date_issued, status
        )
        VALUES('L001', 'external', ?, 4500, '2026-06-18', 'open')
    """, (borrower_db_id,))

    loan_db_id = cursor.lastrowid

    cursor = db.execute("""
        INSERT INTO repayments(repayment_id, amount, date)
        VALUES('R001', 4500, '2026-07-09')
    """)

    repayment_db_id = cursor.lastrowid

    db.execute("""
        INSERT INTO repayment_allocations(repayment_id, loan_id, amount)
        VALUES(?, ?, 4500)
    """, (repayment_db_id, loan_db_id))

    db.commit()

    result = fetch_borrowers_with_outstanding_loans(
        db, 'borrowers', 'borrower'
    )

    assert len(result) == 0

def test_borrower_with_one_repaid_and_one_partly_repaid_loan_is_listed_once(db):

    cursor = db.execute("""
        INSERT INTO borrowers(borrower_id, name)
        VALUES('B001', 'Kano')
    """)

    borrower_db_id = cursor.lastrowid

    cursor = db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, borrower_id,
            amount, date_issued, status
        )
        VALUES('L001', 'external', ?, 4500, '2026-06-18', 'open')
    """, (borrower_db_id,))

    first_loan_db_id = cursor.lastrowid

    cursor = db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, borrower_id,
            amount, date_issued, status
        )
        VALUES('L002', 'external', ?, 2000, '2026-07-01', 'open')
    """, (borrower_db_id,))

    second_loan_db_id = cursor.lastrowid

    cursor = db.execute("""
        INSERT INTO repayments(repayment_id, amount, date)
        VALUES('R001', 4500, '2026-07-09')
    """)

    first_repayment_db_id = cursor.lastrowid

    cursor = db.execute("""
        INSERT INTO repayments(repayment_id, amount, date)
        VALUES('R002', 500, '2026-07-19')
    """)

    second_repayment_db_id = cursor.lastrowid

    db.execute("""
        INSERT INTO repayment_allocations(repayment_id, loan_id, amount)
        VALUES(?, ?, 4500)
    """, (first_repayment_db_id, first_loan_db_id))

    db.execute("""
        INSERT INTO repayment_allocations(repayment_id, loan_id, amount)
        VALUES(?, ?, 500)
    """, (second_repayment_db_id, second_loan_db_id))

    db.commit()

    result = fetch_borrowers_with_outstanding_loans(
        db, 'borrowers', 'borrower'
    )

    assert len(result) == 1
    assert result[0]['borrower_id'] == 'B001'
    assert result[0]['name'] == 'Kano'

# --------------------------------------------------
# FIFO ordering
# --------------------------------------------------

def test_fetch_outstanding_loans_returns_oldest_first(db, member):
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


def test_fetch_outstanding_loans_uses_loan_id_as_tiebreaker(db, member):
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

OUTSTANDING_BALANCE = 100_000  # large on purpose, see note below


def m1_xfail(reason):
    return pytest.mark.xfail(strict=True, reason=f"M1: {reason}")


@pytest.mark.parametrize(
    "amount, expected",
    [
        # Accepted amounts
        ("10", 10.0),
        ("10.5", 10.5),
        ("10.50", 10.50),
        ("0.50", 0.50),
        pytest.param("R10", 10.0, marks=m1_xfail("Repayment prompt does not accept R-prefixed amounts")),
        pytest.param("r10", 10.0, marks=m1_xfail("Repayment prompt does not accept R-prefixed amounts")),
        pytest.param("R 10.50", 10.50, marks=m1_xfail("Repayment prompt does not accept R-prefixed amounts")),
        (" 10 ", 10.0),

        # Rejected amounts
        ("", None),
        (" ", None),
        ("abc", None),
        ("0", None),
        ("0.00", None),
        ("-5", None),
        pytest.param("+100", None, marks=m1_xfail("Repayment prompt accepts explicit plus signs")),
        pytest.param("1_000", None, marks=m1_xfail("Repayment prompt accepts underscores")),
        pytest.param("1e3", None, marks=m1_xfail("Repayment prompt accepts scientific notation")),
        pytest.param("1E3", None, marks=m1_xfail("Repayment prompt accepts scientific notation")),
        pytest.param("nan", None, marks=m1_xfail("Repayment prompt accepts NaN")),
        ("inf", None),  # already rejected: no finite balance is large enough
        pytest.param(".5", None, marks=m1_xfail("Repayment prompt accepts amounts without a leading digit")),
        pytest.param("5.", None, marks=m1_xfail("Repayment prompt accepts amounts without decimal digits")),
        ("1,000", None),
        ("1 000", None),
        ("100,50", None),
        pytest.param("0.001", None, marks=m1_xfail("Repayment prompt accepts more than two decimal places")),
        pytest.param("10.005", None, marks=m1_xfail("Repayment prompt accepts more than two decimal places")),
        ("R-10", None),
        ("10R", None),
        ("RR10", None),
    ],
)
def test_ask_repayment_amount_format(amount, expected):
    if expected is not None:
        # One scripted answer: a re-prompt raises StopIteration and fails
        # the test instead of looping forever.
        with patch("builtins.input", side_effect=[amount]) as mock_input:
            result = ask_repayment_amount("John", OUTSTANDING_BALANCE)

        assert result == expected
        assert mock_input.call_count == 1

    else:
        with patch("builtins.input", side_effect=[amount, "10"]) as mock_input:
            result = ask_repayment_amount("John", OUTSTANDING_BALANCE)

        assert result == 10.0
        assert mock_input.call_count == 2

def test_create_repayment_uses_the_supplied_date(db, member):
    create_loan(db, member, "member", 500, "2026-01-10")

    repayment_id = create_repayment(
        db, 100, [("L001", 100)], date_paid="2026-02-01"
    )

    date = db.execute(
        "SELECT date FROM repayments WHERE id = ?", (repayment_id,)
    ).fetchone()["date"]

    assert date == "2026-02-01"


def test_create_repayment_defaults_to_today(db, member):
    create_loan(db, member, "member", 500, "2026-01-10")

    repayment_id = create_repayment(db, 100, [("L001", 100)])

    date = db.execute(
        "SELECT date FROM repayments WHERE id = ?", (repayment_id,)
    ).fetchone()["date"]

    assert date == datetime.now().strftime("%Y-%m-%d")