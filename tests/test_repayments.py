import pytest, sqlite3

from datetime import datetime

from unittest.mock import patch

from shared_pockets.loans import create_loan

from shared_pockets.ui import retry_until_valid

from shared_pockets.repayments import (
    allocate_repayment,
    validate_repayment_amount,
    create_repayment,
    fetch_borrowers_with_outstanding_loans,
    fetch_outstanding_loans,
)

# --------------------------------------------------
# Fixtures
# --------------------------------------------------
@pytest.fixture
def two_loans():
    """
    Only loan_id and outstanding are actually read by allocate_repayment;
    the other fields are kept for documentation value and future-proofing.
    """
    return [
        {
            'loan_id': 'L001',
            'original': 30000,
            'repaid': 0,
            'outstanding': 30000,
            'date': '2026-01-10',
            'db_id': 1,
            'name': 'John Dube',
        },
        {
            'loan_id': 'L002',
            'original': 50000,
            'repaid': 0,
            'outstanding': 50000,
            'date': '2026-02-15',
            'db_id': 2,
            'name': 'John',
        },
    ]

# --------------------------------------------------
# Repayment Allocation
# --------------------------------------------------
def test_partial_repayment_across_two_loans(two_loans):
    assert allocate_repayment(40000, two_loans) == [
        ("L001", 30000),
        ("L002", 10000),
    ]

def test_repayment_does_not_reach_second_loan(two_loans):
    assert allocate_repayment(20000, two_loans) == [("L001", 20000)]

def test_exact_repayment_allocates_oldest_allocation(two_loans):
    assert allocate_repayment(30000, two_loans) == [("L001", 30000)]

def test_repayment_exceeds_total_outstanding(two_loans):
    assert allocate_repayment(100000, two_loans) == [
        ("L001", 30000),
        ("L002", 50000),
    ]

def test_no_loans_returns_empty_allocations():
    assert allocate_repayment(40000, []) == []

def test_repayment_allocates_across_three_loans():
    loans = [
        {'loan_id': 'L001', 'outstanding': 10000},
        {'loan_id': 'L002', 'outstanding': 20000},
        {'loan_id': 'L003', 'outstanding': 50000},
    ]

    assert allocate_repayment(45000, loans) == [
        ("L001", 10000),
        ("L002", 20000),
        ("L003", 15000),
    ]

def test_allocation_follows_supplied_loan_order():
    loans = [
        {'loan_id': 'L002', 'outstanding': 20000},
        {'loan_id': 'L001', 'outstanding': 10000},
    ]

    assert allocate_repayment(15000, loans) == [("L002", 15000)]

# --------------------------------------------------
# Repayment amount and input validation
# --------------------------------------------------
def test_valid_payment_amount():
    with patch('builtins.input', return_value="200"):
        assert validate_repayment_amount("John", 50000) == 20000

def test_non_numeric_input_then_valid_repayment():
    with patch('builtins.input', side_effect=["hello", "200"]) as mock_input:
        assert retry_until_valid(validate_repayment_amount,"John", 50000) == 20000

    assert mock_input.call_count == 2

def test_repayment_above_outstanding_balance_then_valid_repayment ():
    with patch('builtins.input', side_effect=["600", "400"]) as mock_input:
        assert retry_until_valid(validate_repayment_amount,"John", 50000) == 40000

    assert mock_input.call_count == 2

def test_repayment_one_cent_above_balance_is_rejected():
    with patch('builtins.input', return_value="500.01"):
        with pytest.raises(ValueError):
            validate_repayment_amount("John", 50000)

def test_repayment_equal_to_outstanding_balance():
    with patch('builtins.input', return_value="500"):
        assert validate_repayment_amount("John", 50000) == 50000

def test_repayment_greater_than_zero():
    with patch('builtins.input', return_value="0.01"):
        assert validate_repayment_amount("John", 50000) == 1

def test_repayment_of_0_50_is_valid():
    with patch('builtins.input', return_value="0.50"):
        assert validate_repayment_amount("John", 50000) == 50

def test_repayment_of_zero_is_reprompted():
    with patch('builtins.input', side_effect=["0", "200"]) as mock_input:
        assert retry_until_valid(validate_repayment_amount,"John", 50000) == 20000

    assert mock_input.call_count == 2

# --------------------------------------------------
# Repayment creation and Database transactions
# --------------------------------------------------
def test_create_repayment_records_payment_and_allocation(db, member):

    cursor = db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, member_id,
            amount_cents, date_issued, status
        )
        VALUES('L001', 'member', ?, 200000, '2026-08-18', 'open')
    """, (member,))

    member_loan_db_id = cursor.lastrowid

    repayment_amount = 50000
    allocations = [("L001", 50000)]

    repayment_db_id = create_repayment(db, repayment_amount, allocations)

    repayment = db.execute("""
        SELECT id, amount_cents
        FROM repayments
        WHERE id = ?
    """, (repayment_db_id,)).fetchone()

    repayment_allocations = db.execute("""
        SELECT repayment_id, loan_id, amount_cents
        FROM repayment_allocations
        WHERE repayment_id = ?
    """, (repayment_db_id,)).fetchone()

    assert repayment is not None
    assert repayment['amount_cents'] == repayment_amount

    assert repayment_allocations is not None
    assert repayment_allocations['repayment_id'] == repayment_db_id
    assert repayment_allocations['loan_id'] == member_loan_db_id
    assert repayment_allocations['amount_cents'] == repayment_amount

def test_invalid_repayment_rollback(db, member):

    db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, member_id,
            amount_cents, date_issued, status
        )
        VALUES('L001', 'member', ?, 800, '2026-08-18', 'open')
    """, (member,))

    db.commit()

    amount_cents = 250
    allocations = [('L001', None)]

    with pytest.raises(sqlite3.IntegrityError):
        create_repayment(db, amount_cents, allocations)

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
            amount_cents, date_issued, status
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

# --------------------------------------------------
# Borrowers with outstanding loans
# --------------------------------------------------
def test_member_with_outstanding_loan(db, member):

    db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, member_id,
            amount_cents, date_issued, status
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
            amount_cents, date_issued, status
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
            amount_cents, date_issued, status
        )
        VALUES('L001', 'external', ?, 4500, '2026-06-18', 'open')
    """, (borrower_db_id,))

    loan_db_id = cursor.lastrowid

    cursor = db.execute("""
        INSERT INTO repayments(repayment_id, amount_cents, date)
        VALUES('R001', 4500, '2026-07-09')
    """)

    repayment_db_id = cursor.lastrowid

    db.execute("""
        INSERT INTO repayment_allocations(repayment_id, loan_id, amount_cents)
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
            amount_cents, date_issued, status
        )
        VALUES('L001', 'external', ?, 4500, '2026-06-18', 'open')
    """, (borrower_db_id,))

    first_loan_db_id = cursor.lastrowid

    cursor = db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, borrower_id,
            amount_cents, date_issued, status
        )
        VALUES('L002', 'external', ?, 2000, '2026-07-01', 'open')
    """, (borrower_db_id,))

    second_loan_db_id = cursor.lastrowid

    cursor = db.execute("""
        INSERT INTO repayments(repayment_id, amount_cents, date)
        VALUES('R001', 4500, '2026-07-09')
    """)

    first_repayment_db_id = cursor.lastrowid

    cursor = db.execute("""
        INSERT INTO repayments(repayment_id, amount_cents, date)
        VALUES('R002', 500, '2026-07-19')
    """)

    second_repayment_db_id = cursor.lastrowid

    db.execute("""
        INSERT INTO repayment_allocations(repayment_id, loan_id, amount_cents)
        VALUES(?, ?, 4500)
    """, (first_repayment_db_id, first_loan_db_id))

    db.execute("""
        INSERT INTO repayment_allocations(repayment_id, loan_id, amount_cents)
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

# --------------------------------------------------
# Repayment storage and Integer precision
# --------------------------------------------------
def test_repayment_stored_as_integer(db, member):
    create_loan(
        db, member, "member", 20000, "2026-01-01"
    )

    repayment_id = create_repayment(
        db, 10050, [("L001", 10050)]
    )

    repayment = db.execute(
        """
        SELECT amount_cents
        FROM repayments
        WHERE id = ?
        """,
        (repayment_id,),
    ).fetchone()

    amount_type = db.execute("""
        SELECT typeof(amount_cents)
        FROM repayments
    """).fetchone()[0]

    assert amount_type == 'integer'
    assert repayment["amount_cents"] == 10050
    assert isinstance(repayment["amount_cents"], int)

def test_allocation_stored_as_integer(db, member):
    create_loan(
        db, member, "member", 10000, "2026-01-01"
    )

    repayment_id = create_repayment(
        db, 5050, [("L001", 5050)]
    )

    allocation = db.execute(
        """
        SELECT amount_cents
        FROM repayment_allocations
        WHERE repayment_id = ?
        """,
        (repayment_id,),
    ).fetchone()

    amount_type = db.execute("""
        SELECT typeof(amount_cents)
        FROM repayment_allocations
    """).fetchone()[0]

    assert amount_type == 'integer'
    assert allocation["amount_cents"] == 5050
    assert isinstance(allocation["amount_cents"], int)

def test_cents_repayment_allocation(db, member):
    loan_id = create_loan(
        db, member, "member", 30, "2026-01-01"
    )

    loan_db_id = db.execute(
        "SELECT id FROM loans WHERE loan_id = ?",
        (loan_id,),
    ).fetchone()["id"]

    create_repayment(db, 10, [(loan_id, 10)])
    create_repayment(db, 20, [(loan_id, 20)])

    total_allocated = db.execute(
        """
        SELECT SUM(amount_cents)
        FROM repayment_allocations
        WHERE loan_id = ?
        """,
        (loan_db_id,),
    ).fetchone()[0]

    assert total_allocated == 30
    assert isinstance(total_allocated, int)

def test_multiple_cents_allocations_have_no_floating_point_residue(db, member):
    loan_id = create_loan(
        db, member, "member", 100, "2026-01-01"
    )

    loan_db_id = db.execute(
        "SELECT id FROM loans WHERE loan_id = ?",
        (loan_id,),
    ).fetchone()["id"]

    amounts = (10, 20, 30, 15, 25)

    for index, amount in enumerate(amounts, start=1):
        create_repayment(
            db,
            amount,
            [(loan_id, amount)],
            date_paid=f"2026-01-{index:02}",
        )

    total_allocated = db.execute(
        """
        SELECT SUM(amount_cents)
        FROM repayment_allocations
        WHERE loan_id = ?
        """,
        (loan_db_id,),
    ).fetchone()[0]

    assert total_allocated == 100
    assert isinstance(total_allocated, int)