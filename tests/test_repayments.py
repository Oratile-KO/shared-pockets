import pytest
from unittest.mock import patch
import unittest
from shared_pockets.repayments import (
    allocate_repayment,
    ask_repayment_amount,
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

class TestAllocateRepayment:

    def test_partial_repayment_across_two_loans(self, two_loans):
        assert allocate_repayment(400, two_loans) == [
            ("L001", 300.0),
            ("L002", 100.0),
        ]

    def test_repayment_does_not_reach_second_loan(self, two_loans):
        assert allocate_repayment(200, two_loans) == [("L001", 200.0)]

    def test_exact_repayment_allocates_oldest_allocation(self, two_loans):
        assert allocate_repayment(300, two_loans) == [("L001", 300.0)]

    def test_repayment_exceeds_total_outstanding(self, two_loans):
        assert allocate_repayment(1000, two_loans) == [
            ("L001", 300.0),
            ("L002", 500.0),
        ]

    def test_no_loans_returns_empty_allocations(self):
        assert allocate_repayment(400, []) == []

    def test_repayment_allocates_across_three_loans(self):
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

    def test_allocation_follows_supplied_loan_order(self):
        loans = [
            {'loan_id': 'L002', 'outstanding': 200.0},
            {'loan_id': 'L001', 'outstanding': 100.0},
        ]

        assert allocate_repayment(150, loans) == [("L002", 150)]


class TestValidateRepayment:

    def test_valid_payment_amount(self):
        with patch('builtins.input', return_value="200"):
            assert ask_repayment_amount("John", 500) == 200.0

    def test_non_numeric_input_then_valid_repayment(self):
        with patch('builtins.input', side_effect=["hello", "200"]) as mock_input:
            assert ask_repayment_amount("John", 500) == 200.0

        assert mock_input.call_count == 2

    def test_repayment_below_minimum_then_valid_repayment(self):
        with patch('builtins.input', side_effect=["0.0", "200"]) as mock_input:
            assert ask_repayment_amount("John", 500) == 200.0

        assert mock_input.call_count == 2

    def test_repayment_above_outstanding_balance_then_valid_repayment(self):
        with patch('builtins.input', side_effect=["600", "400"]) as mock_input:
            assert ask_repayment_amount("John", 500) == 400.0

        assert mock_input.call_count == 2

    def test_repayment_equal_to_outstanding_balance(self):
        with patch('builtins.input', return_value="500"):
            assert ask_repayment_amount("John", 500) == 500.0

    def test_repayment_equal_to_minimum_amount(self):
        with patch('builtins.input', return_value="1"):
            assert ask_repayment_amount("John", 500) == 1.0