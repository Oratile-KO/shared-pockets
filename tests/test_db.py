import sqlite3
import pytest

from unittest.mock import call, Mock, patch

from shared_pockets.db import create_tables
from shared_pockets.members import fetch_member_db_id
from shared_pockets.contributions import (
    add_contribution,
    validate_contribution_amount,
    insert_contribution,
    ask_member_db_id,
)
from shared_pockets.repayments import (
    create_repayment,
    fetch_borrowers_with_outstanding_loans,
)

class TestTableCreation:

    def test_create_tables(self, db):
        expected_table_names = {
            'members',
            'contributions',
            'loans',
            'repayments',
            'repayment_allocations',
            'borrowers'
        }

        create_tables(db)

        tables = db.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
                AND name NOT LIKE 'sqlite_%'
            ORDER BY name;
        """).fetchall()

        returned_table_names = {table[0] for table in tables}

        assert returned_table_names == expected_table_names

    def test_contribution_rejects_invalid_member(self, db):
        create_tables(db)

        with pytest.raises(sqlite3.IntegrityError):
            db.execute("""
                INSERT INTO contributions(member_id, amount, date)
                VALUES(1, 300, '2026-01-15')
            """)

    def test_contribution_accepts_valid_member(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Kano','2026-01-15')
        """)

        member_db_id = cursor.lastrowid

        db.execute("""
            INSERT INTO contributions(member_id, amount, date)
            VALUES(?, 300, '2026-01-15')
        """, (member_db_id,))

        contribution = db.execute("""
            SELECT *
            FROM contributions
        """).fetchone()

        assert contribution['amount'] == 300
        assert contribution['member_id'] == member_db_id

    def test_duplicate_member_id_rejected(self, db):
        create_tables(db)

        db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-01-19')
        """)

        with pytest.raises(sqlite3.IntegrityError):
            db.execute("""
                INSERT INTO members(member_id, name, date_joined)
                VALUES('M001', 'Lemo','2026-02-20')
            """)

    def test_member_loan_rejects_external_borrower_id(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO borrowers(borrower_id, name)
            VALUES('B001', 'Sli')
        """)

        borrower_db_id = cursor.lastrowid

        with pytest.raises(sqlite3.IntegrityError) as context:
            db.execute("""
                INSERT INTO loans(
                    loan_id, borrower_type, borrower_id,
                    amount, date_issued, status
                )
                VALUES('L001', 'member', ?, 4500, '2026-06-18', 'open')
            """, (borrower_db_id,))

        assert context.value.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_CHECK

    def test_member_loan_accepts_valid_member(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Kano','2026-03-26')
        """)

        member_db_id = cursor.lastrowid

        db.execute("""
            INSERT INTO loans(
                loan_id, borrower_type, member_id,
                amount, date_issued, status
            )
            VALUES('L001', 'member', ?, 2000, '2026-08-18', 'open')
        """, (member_db_id,))

        loan = db.execute("""
            SELECT *
            FROM loans
        """).fetchone()

        assert loan['borrower_type'] == 'member'
        assert loan['member_id'] == member_db_id
        assert loan['borrower_id'] is None
        assert loan['amount'] == 2000

    def test_external_loan_accepts_valid_external_borrower(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO borrowers(borrower_id, name)
            VALUES('B001', 'James')
        """)

        borrower_db_id = cursor.lastrowid

        db.execute("""
            INSERT INTO loans(
                loan_id, borrower_type, borrower_id,
                amount, date_issued, status
            )
            VALUES('L001', 'external', ?, 1500, '2026-04-12', 'open')
        """, (borrower_db_id,))

        loan = db.execute("""
            SELECT *
            FROM loans
        """).fetchone()

        assert loan['borrower_type'] == 'external'
        assert loan['member_id'] is None
        assert loan['borrower_id'] == borrower_db_id
        assert loan['amount'] == 1500


    def test_create_repayment_records_payment_and_allocation(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Kano','2026-03-26')
        """)

        member_db_id = cursor.lastrowid

        cursor = db.execute("""
            INSERT INTO loans(
                loan_id, borrower_type, member_id,
                amount, date_issued, status
            )
            VALUES('L001', 'member', ?, 2000, '2026-08-18', 'open')
        """, (member_db_id,))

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

    def test_invalid_repayment_rollback(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Lebo','2026-09-13')
        """)

        member_db_id = cursor.lastrowid

        db.execute("""
            INSERT INTO loans(
                loan_id, borrower_type, member_id,
                amount, date_issued, status
            )
            VALUES('L001', 'member', ?, 800, '2026-08-18', 'open')
        """, (member_db_id,))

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

        member = db.execute("""
            SELECT name
            FROM members
        """).fetchone()

        loan = db.execute("""
            SELECT loan_id
            FROM loans
        """).fetchone()

        assert repayment == 0
        assert repayment_allocations == 0
        assert member['name'] == 'Lebo'
        assert loan['loan_id'] == 'L001'

    def test_create_payment_rejects_empty_repayment_allocations(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        member_db_id = cursor.lastrowid

        db.execute("""
            INSERT INTO loans(
                loan_id, borrower_type, member_id,
                amount, date_issued, status
            )
            VALUES('L001', 'member', ?, 800, '2026-08-18', 'open')
        """, (member_db_id,))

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

    def test_add_contribution_current_behavior(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        expected_member_db_id = cursor.lastrowid

        db.commit()

        with patch('builtins.input', side_effect=["M001", "200"]):
            add_contribution(db)

        contribution = db.execute("""
            SELECT member_id, amount
            FROM contributions
        """).fetchone()

        contributions_recorded = db.execute("""
            SELECT COUNT(*)
            FROM contributions
        """).fetchone()[0]

        assert contribution['member_id'] == expected_member_db_id
        assert contribution['amount'] == 200.0
        assert contributions_recorded == 1

    def test_add_contribution_invalid_member_then_valid_member(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        expected_member_db_id = cursor.lastrowid

        db.commit()

        with patch('builtins.input', side_effect=["M002", "M001", "200"]) as mock_input:
            with patch('builtins.print') as mock_print:
                add_contribution(db)

        contribution = db.execute("""
            SELECT member_id, amount
            FROM contributions
        """).fetchone()

        contributions_recorded = db.execute("""
            SELECT COUNT(*)
            FROM contributions
        """).fetchone()[0]

        assert contribution['member_id'] == expected_member_db_id
        assert contribution['amount'] == 200.0
        assert contributions_recorded == 1
        assert mock_input.call_count == 3

        assert mock_print.call_args_list == [
            call('Member ID not found! Please try again.'),
            call('Contribution added successfully!')
        ]

    def test_add_contribution_member_id_normalization(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        expected_member_db_id = cursor.lastrowid

        db.commit()

        with patch('builtins.input', side_effect=["  m001  ", "200"]):
            add_contribution(db)

        contribution = db.execute("""
            SELECT member_id, amount
            FROM contributions
        """).fetchone()

        contributions_recorded = db.execute("""
            SELECT COUNT(*)
            FROM contributions
        """).fetchone()[0]

        assert contribution['member_id'] == expected_member_db_id
        assert contribution['amount'] == 200.0
        assert contributions_recorded == 1

    def test_get_member_db_id_with_valid_member(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        expected_member_db_id = cursor.lastrowid

        db.commit()

        member_id = 'M001'

        returned_member_db_id = fetch_member_db_id(db, member_id)

        assert returned_member_db_id == expected_member_db_id

    def test_get_member_db_id_with_invalid_member(self, db):
        create_tables(db)

        db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        db.commit()

        member_id = 'M999'

        returned_member_db_id = fetch_member_db_id(db, member_id)

        assert returned_member_db_id is None

    def test_reject_contribution_amount_below_limit(self):
        amount = '0.0'

        with pytest.raises(
            ValueError,
            match='Amount must be greater than R0, please try again!'
        ):
            validate_contribution_amount(amount)

    def test_reject_invalid_contribution_amount_custom_message(self):
        amount = 'abc'

        with pytest.raises(
            ValueError,
            match='Invalid amount. Please enter a numeric value!'
        ):
            validate_contribution_amount(amount)

    def test_accept_valid_contribution_amount(self):
        amount = '234.60'
        expected_amount = 234.6

        contribution_amount = validate_contribution_amount(amount)

        assert contribution_amount == expected_amount

    def test_valid_member_db_id(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        expected_member_db_id = cursor.lastrowid

        db.commit()

        with patch('builtins.input', return_value="M001"):
            member_db_id = ask_member_db_id(db)

        assert member_db_id == expected_member_db_id

    def test_reprompts_after_empty_member_id(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        expected_member_db_id = cursor.lastrowid

        db.commit()

        with patch('builtins.input', side_effect=[' ', 'M001']) as mock_input:
            with patch('builtins.print') as mock_print:
                member_db_id = ask_member_db_id(db)

        assert member_db_id == expected_member_db_id
        assert mock_input.call_count == 2
        mock_print.assert_called_once_with(
            'Member ID cannot be empty! Please try again.'
        )

    def test_reprompts_after_member_id_not_found(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        expected_member_db_id = cursor.lastrowid

        db.commit()

        with patch('builtins.input', side_effect=['M999', 'M001']) as mock_input:
            with patch('builtins.print') as mock_print:
                member_db_id = ask_member_db_id(db)

        assert member_db_id == expected_member_db_id
        assert mock_input.call_count == 2
        mock_print.assert_called_once_with(
            'Member ID not found! Please try again.'
        )

    def test_invalid_amount_then_valid_amount_in_full_function(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        expected_member_db_id = cursor.lastrowid

        db.commit()

        with patch('builtins.input', side_effect=['M001', 'abc', '200']) as mock_input:
            with patch('builtins.print') as mock_print:
                add_contribution(db)

        number_of_contributions = db.execute("""
            SELECT COUNT(*)
            FROM contributions
        """).fetchone()[0]

        contribution = db.execute("""
            SELECT member_id, amount
            FROM contributions
        """).fetchone()

        assert mock_input.call_count == 3
        assert number_of_contributions == 1
        assert contribution['amount'] == 200.0
        assert contribution['member_id'] == expected_member_db_id

        assert mock_print.call_args_list == [
            call('Invalid amount. Please enter a numeric value!'),
            call('Contribution added successfully!')
        ]

    def test_add_contribution_database_error_rollback(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        expected_member_db_id = cursor.lastrowid

        db.commit()

        db.execute("""
            CREATE TRIGGER insert_contribution
            BEFORE INSERT ON contributions
            BEGIN
                SELECT RAISE(ABORT, 'Simulated contribution failure');
            END;
        """)

        database = Mock(wraps=db)

        with patch('builtins.input', side_effect=["M001", "215"]) as mock_input:
            with pytest.raises(
                sqlite3.IntegrityError,
                match='Simulated contribution failure'
            ):
                add_contribution(database)

        members = db.execute("""
            SELECT id, name
            FROM members
        """).fetchall()[0]

        members_count = db.execute("""
            SELECT COUNT(*)
            FROM members
        """).fetchone()[0]

        contributions_count = db.execute("""
            SELECT COUNT(*)
            FROM contributions
        """).fetchone()[0]

        database.rollback.assert_called_once()

        assert mock_input.call_count == 2
        assert members_count == 1
        assert contributions_count == 0
        assert members["id"] == expected_member_db_id
        assert members["name"] == 'Mosa'

    def test_valid_insert_contributions(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        member_db_id = cursor.lastrowid

        db.commit()

        amount = 250
        date = '2026-09-01'

        insert_contribution(db, member_db_id, amount, date)

        contribution = db.execute("""
            SELECT member_id, amount, date
            FROM contributions
        """).fetchone()

        contributions_count = db.execute("""
            SELECT COUNT(*)
            FROM contributions
        """).fetchone()[0]

        assert contribution['member_id'] == member_db_id
        assert contribution['amount'] == amount
        assert contribution['date'] == date
        assert contributions_count == 1

    def test_insert_contributions_rollback(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        member_db_id = cursor.lastrowid

        db.commit()

        amount = 250
        date = '2026-09-01'

        db.execute("""
            CREATE TRIGGER insert_contribution
            BEFORE INSERT ON contributions
            BEGIN
                SELECT RAISE(ABORT, 'Simulated contribution failure');
            END;
        """)

        database = Mock(wraps=db)

        with pytest.raises(
            sqlite3.IntegrityError,
            match='Simulated contribution failure'
        ):
            insert_contribution(database, member_db_id, amount, date)

        contributions_count = db.execute("""
            SELECT COUNT(*)
            FROM contributions
        """).fetchone()[0]

        members = db.execute("""
            SELECT id, name
            FROM members
        """).fetchall()[0]

        database.rollback.assert_called_once()

        assert contributions_count == 0
        assert members["id"] == member_db_id
        assert members["name"] == 'Mosa'

    def test_member_with_outstanding_loan(self, db):
        create_tables(db)

        cursor = db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Mosa','2026-09-13')
        """)

        member_db_id = cursor.lastrowid

        db.execute("""
            INSERT INTO loans(
                loan_id, borrower_type, member_id,
                amount, date_issued, status
            )
            VALUES('L001', 'member', ?, 4500, '2026-06-18', 'open')
        """, (member_db_id,))

        db.commit()

        result = fetch_borrowers_with_outstanding_loans(
            db, 'members', 'member'
        )

        assert len(result) == 1
        assert result[0]["db_id"] == member_db_id
        assert result[0]["member_id"] == "M001"
        assert result[0]["name"] == "Mosa"

    def test_external_borrower_with_outstanding_loan(self, db):
        create_tables(db)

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

    def test_borrower_with_fully_repaid_loan(self, db):
        create_tables(db)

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

    def test_borrower_with_multiple_loans_outstanding(self, db):
        create_tables(db)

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

        db.execute("""
            INSERT INTO loans(
                loan_id, borrower_type, borrower_id,
                amount, date_issued, status
            )
            VALUES('L002', 'external', ?, 2000, '2026-07-01', 'open')
        """, (borrower_db_id,))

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
        """, (second_repayment_db_id, first_loan_db_id + 1))

        db.commit()

        result = fetch_borrowers_with_outstanding_loans(
            db, 'borrowers', 'borrower'
        )

        assert len(result) == 1
        assert result[0]['borrower_id'] == 'B001'
        assert result[0]['name'] == 'Kano'
