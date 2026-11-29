import pytest
from unittest.mock import patch
import unittest
from shared_pockets.repayments import (
    allocate_repayment,
    ask_repayment_amount,
    fetch_outstanding_loans,
    add_repayment,
)

class TestAllocateRepayment(unittest.TestCase):

    def setUp(self):
        self.loans = [
            {
                'loan_id': 'L001',
                'original': 300.0,
                'repaid': 0.0,
                'outstanding': 300.0,
                'date': '2026-01-10',
                'db_id': 1,
                'name': 'John Dube'
            },
            {
                'loan_id': 'L002',
                'original': 500.0,
                'repaid': 0.0,
                'outstanding': 500.0,
                'date': '2026-02-15',
                'db_id': 2,
                'name': 'John'
            }
        ]

    def test_partial_repayment_across_two_loans(self):
        repayment_amount = 400
        repayment_allocations = allocate_repayment(repayment_amount, self.loans)
        expected_results = [("L001", 300.0), ("L002", 100.0)]

        self.assertEqual(repayment_allocations, expected_results)

    def test_repayment_does_not_reach_second_loan(self):
        #self.loans.clear()
        repayment_amount = 200
        repayment_allocations = allocate_repayment(repayment_amount, self.loans)
        expected_results = [("L001", 200.0)]

        self.assertEqual(repayment_allocations, expected_results)

    def test_exact_repayment_allocates_oldest_allocation(self):
        repayment_amount = 300
        repayment_allocations = allocate_repayment(repayment_amount, self.loans)
        expected_results = [("L001", 300.0)]

        self.assertEqual(repayment_allocations, expected_results)

    def test_repayment_exceeds_total_outstanding(self):
        repayment_amount = 1000
        repayment_allocations = allocate_repayment(repayment_amount, self.loans)
        expected_results = [("L001", 300.0), ("L002", 500.0)]

        self.assertEqual(repayment_allocations, expected_results)

    def test_no_loans_returns_empty_allocations(self):
        repayment_amount =  400
        repayment_allocations = allocate_repayment(repayment_amount, [])
        expected_results = []

        self.assertEqual(repayment_allocations, expected_results)

    def test_repayment_allocates_across_three_loans(self):
        repayment_amount =  450
        loans = [
        {
            'loan_id': 'L001',
            'original': 100.0,
            'repaid': 0.0,
            'outstanding': 100.0,
            'date': '2026-01-10',
            'db_id': 1,
            'name': 'John'
        },
        {
            'loan_id': 'L002',
            'original':200.0,
            'repaid': 0.0,
            'outstanding': 200.0,
            'date': '2026-02-15',
            'db_id': 2,
            'name': 'John'
        },
        {
            'loan_id': 'L003',
            'original': 500.0,
            'repaid': 0.0,
            'outstanding': 500.0,
            'date': '2026-02-17',
            'db_id': 3,
            'name': 'John'
        }
        ]

        repayment_allocations = allocate_repayment(repayment_amount, loans)
        expected_results = [("L001", 100.0), ("L002", 200.0), ("L003", 150.0)]

        self.assertEqual(repayment_allocations, expected_results)

    def test_allocation_follows_supplied_loan_order(self):
        repayment_amount = 150
        loans = [
            {
                'loan_id': 'L002',
                'outstanding': 200.0,
            },
            {
                'loan_id': 'L001',
                'outstanding': 100.0
            }
        ]

        repayment_allocations = allocate_repayment(repayment_amount, loans)
        expected_results = [("L002", 150)]

        self.assertEqual(repayment_allocations, expected_results)

class TestValidateRepayment(unittest.TestCase):

    def test_valid_payment_amount(self):
        with patch('builtins.input', return_value="200"):
            repayment_amount = ask_repayment_amount("John", 500)

        self.assertEqual(repayment_amount, 200.0)

    def test_non_numeric_input_then_valid_repayment(self):
        with patch('builtins.input', side_effect=["hello", "200"]) as mock_input:
            repayment_amount = ask_repayment_amount("John", 500)

        self.assertEqual(repayment_amount, 200.0)
        self.assertEqual(mock_input.call_count, 2)

    def test_repayment_below_minimum_then_valid_repayment(self):
        with patch('builtins.input', side_effect=["0.0", "200"]) as mock_input:
            repayment_amount = ask_repayment_amount("John", 500)

        self.assertEqual(repayment_amount, 200.0)
        self.assertEqual(mock_input.call_count, 2)

    def test_repayment_above_outstanding_balance_then_valid_repayment(self):
        with patch('builtins.input', side_effect=["600", "400"]) as mock_input:
            repayment_amount = ask_repayment_amount("John", 500)

        self.assertEqual(repayment_amount, 400.0)
        self.assertEqual(mock_input.call_count, 2)

    def test_repayment_equal_to_outstanding_balance(self):
        with patch('builtins.input',  return_value = "500"):
            repayment_amount = ask_repayment_amount("John", 500)

        self.assertEqual(repayment_amount, 500.0)

    def test_repayment_equal_to_minimum_amount(self):
        with patch('builtins.input',  return_value="1"):
            repayment_amount = ask_repayment_amount("John", 500)

        self.assertEqual(repayment_amount, 1.0)

def test_partially_repaid_loan(db):
    cursor = db.cursor()

    cursor.execute("""
        INSERT INTO borrowers (borrower_id, name)
        VALUES ('B001', 'Kano')
    """)

    borrower_db_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO loans (
            loan_id, borrower_type, borrower_id,
            amount, date_issued, status
        )
        VALUES ('L001', 'external', ?, 4500, '2026-06-18', 'open')
    """, (borrower_db_id,))

    loan_db_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO repayments (repayment_id, amount, date)
        VALUES ('R001', 500, '2026-07-09')
    """)

    repayment_db_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO repayment_allocations (
            repayment_id, loan_id, amount
        )
        VALUES (?, ?, 500)
    """, (repayment_db_id, loan_db_id))

    db.commit()

    results = fetch_outstanding_loans(db, 'borrowers', 'borrower', 'B001')

    assert len(results) == 1
    assert results[0]['db_id'] == borrower_db_id
    assert results[0]['loan_id'] == 'L001'
    assert results[0]['name'] == 'Kano'
    assert results[0]['original'] == 4500
    assert results[0]['repaid'] == 500
    assert results[0]['outstanding'] == 4000

def test_fully_repaid_loan(db):
    cursor = db.cursor()

    cursor.execute("""
        INSERT INTO borrowers (borrower_id, name)
        VALUES ('B001', 'Kano')
    """)

    borrower_db_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO loans (
            loan_id, borrower_type, borrower_id,
            amount, date_issued, status
        )
        VALUES ('L001', 'external', ?, 4500, '2026-06-18', 'open')
    """, (borrower_db_id,))

    loan_db_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO repayments (repayment_id, amount, date)
        VALUES ('R001', 4500, '2026-07-09')
    """)

    repayment_db_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO repayment_allocations (
            repayment_id, loan_id, amount
        )
        VALUES (?, ?, 4500)
    """, (repayment_db_id, loan_db_id))

    db.commit()

    results = fetch_outstanding_loans(db, 'borrowers', 'borrower', 'B001')

    assert len(results) == 0

def test_outstanding_loans_fifo_order(db):
    cursor = db.cursor()

    cursor.execute("""
        INSERT INTO borrowers (borrower_id, name)
        VALUES ('B001', 'Kano')
    """)

    borrower_db_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO loans (
            loan_id, borrower_type, borrower_id,
            amount, date_issued, status
        )
        VALUES ('L002', 'external', ?, 2000, '2026-07-01', 'open')
    """, (borrower_db_id,))

    cursor.execute("""
        INSERT INTO loans (
            loan_id, borrower_type, borrower_id,
            amount, date_issued, status
        )
        VALUES ('L001', 'external', ?, 4500, '2026-06-18', 'open')
    """, (borrower_db_id,))

    db.commit()

    results = fetch_outstanding_loans(db, 'borrowers', 'borrower', 'B001')

    assert len(results) == 2
    assert [(loan['loan_id'], loan['original']) for loan in results] == [
        ("L001", 4500.0),
        ("L002", 2000.0)
    ]

def test_add_repayment_current_behaviour(db, monkeypatch):
    cursor = db.cursor()

    cursor.execute("""
        INSERT INTO borrowers (borrower_id, name)
        VALUES ('B001', 'Kano')
    """)

    borrower_db_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO loans (
            loan_id, borrower_type, borrower_id,
            amount, date_issued, status
        )
        VALUES ('L001', 'external', ?, 4500, '2026-06-18', 'open')
    """, (borrower_db_id,))

    loan_db_id = cursor.lastrowid

    db.commit()

    inputs = iter(['2', 'B001', '2560', '3'])
    
    monkeypatch.setattr('builtins.input', lambda _: next(inputs))
    add_repayment(db)
    
    repayment = db.execute("""
        SELECT amount FROM repayments
    """).fetchone()

    allocation = db.execute("""
        SELECT loan_id, amount FROM repayment_allocations
    """).fetchone()

    assert repayment["amount"] == 2560
    assert allocation["loan_id"] == loan_db_id
    assert allocation["amount"] == 2560

    results = db.execute("""
        SELECT
        loans.amount - COALESCE(SUM(repayment_allocations.amount), 0)
            AS outstanding
        FROM loans
        LEFT JOIN repayment_allocations
            ON repayment_allocations.loan_id = loans.id
        WHERE loans.id = ?
        GROUP BY loans.id
        """, (loan_db_id,)).fetchone()

    assert results["outstanding"] == 1940.0

@pytest.fixture
def loans():
    return [
        {"loan_id": "L001", "outstanding": 300.0},
        {"loan_id": "L002", "outstanding": 500.0},
    ]

def test_allocate_repayment_across_multiple_loans(loans):
    result = allocate_repayment(400, loans)

    assert result == [
        ("L001", 300.0),
        ("L002", 100.0),
    ]

def test_allocate_repayment_partial_first_loan(loans):
    result = allocate_repayment(200, loans)

    assert result == [
        ("L001", 200.0),
    ]

def test_allocate_repayment_exact_first_loan(loans):
    result = allocate_repayment(300, loans)

    assert result == [
        ("L001", 300.0),
    ]

def test_allocate_repayment_exceeding_total_outstanding(loans):
    result = allocate_repayment(1000, loans)

    assert result == [
        ("L001", 300.0),
        ("L002", 500.0),
    ]

def test_allocate_repayment_with_no_loans():
    result = allocate_repayment(400, [])

    assert result == []