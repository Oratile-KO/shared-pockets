import unittest, sqlite3
from unittest.mock import call, Mock, patch
from shared_pockets.db import create_tables
from shared_pockets.members import fetch_member_db_id
from shared_pockets.contributions import (
    add_contribution,
    validate_contribution_amount,
    insert_contribution,
    ask_member_db_id
)
from shared_pockets.repayments import (
    create_repayment,
    fetch_borrowers_with_outstanding_loans,
)

class TestTableCreation(unittest.TestCase):

    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.cursor = self.conn.cursor()

    def tearDown(self):
        self.conn.close()

    def test_create_tables(self):
        expected_table_names = {'members', 'contributions', 'loans', 'repayments', 'repayment_allocations', 'borrowers'}
        create_tables(self.conn)
        self.cursor.execute("""
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'table'
                        AND name NOT LIKE 'sqlite_%'
                    ORDER BY name;
                """)

        tables = self.cursor.fetchall()

        returned_table_names = set()

        for table in tables:
            returned_table_names.add(table[0])

        self.assertEqual(returned_table_names, expected_table_names)
    
    def test_contribution_rejects_invalid_member(self):
        create_tables(self.conn)
        
        with self.assertRaises(sqlite3.IntegrityError):
            self.cursor.execute("""
                    INSERT INTO contributions(member_id, amount, date)
                    VALUES(1, 300, '2026-01-15')
                """)
        
    def test_contribution_accepts_valid_member(self):
        create_tables(self.conn)
        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Kano','2026-01-15')
                    """)
        
        member_db_id = self.cursor.lastrowid
        
        self.cursor.execute("""
                    INSERT INTO contributions(member_id, amount, date)
                    VALUES(?, 300, '2026-01-15')
                """, (member_db_id,))

        self.cursor.execute("""
                            SELECT *
                            FROM contributions
                     """)

        contributions = self.cursor.fetchone()

        returned_contribution = contributions['amount']
        expected_contribution = 300

        self.assertEqual(returned_contribution, expected_contribution)
        self.assertEqual(contributions['member_id'], member_db_id)
            
    def test_duplicate_member_id_rejected(self):
        create_tables(self.conn)
        
        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-01-19')
                    """)
        
        with self.assertRaises(sqlite3.IntegrityError):
            self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Lemo','2026-02-20')
                    """)

    def test_member_loan_rejects_external_borrower_id(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO borrowers(borrower_id, name)
                        VALUES('B001', 'Sli')
                """)

        borrower_db_id = self.cursor.lastrowid

        with self.assertRaises(sqlite3.IntegrityError) as context:
            self.cursor.execute("""
                        INSERT INTO loans(loan_id, borrower_type, borrower_id, amount, date_issued, status)
                        VALUES('L001', 'member', ?, 4500, '2026-06-18', 'open')        
                """, (borrower_db_id,))

        self.assertEqual(context.exception.sqlite_errorcode, sqlite3.SQLITE_CONSTRAINT_CHECK)

    def test_member_loan_accepts_valid_member(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Kano','2026-03-26')
                    """)

        member_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO loans(loan_id, borrower_type, member_id, amount, date_issued, status)
                        VALUES('L001', 'member', ?, 2000, '2026-08-18', 'open')        
                """, (member_db_id,))

        self.cursor.execute("""
                        SELECT *
                        FROM loans
                """)

        loans  = self.cursor.fetchone()

        expected_borrower_type = 'member'
        expected_member_id = member_db_id
        expected_borrower_id = None
        expected_loan_amount = 2000

        self.assertEqual(loans['borrower_type'], expected_borrower_type)
        self.assertEqual(loans['member_id'], expected_member_id)
        self.assertEqual(loans['borrower_id'], expected_borrower_id)
        self.assertEqual(loans['amount'], expected_loan_amount)
            
    def test_external_loan_accepts_valid_external_borrower(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO borrowers(borrower_id, name)
                        VALUES('B001', 'James')
                    """)

        borrower_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO loans(loan_id, borrower_type, borrower_id, amount, date_issued, status)
                        VALUES('L001', 'external', ?, 1500, '2026-04-12', 'open')        
                """, (borrower_db_id,))

        self.cursor.execute("""
                        SELECT *
                        FROM loans
                """)

        loans  = self.cursor.fetchone()

        expected_borrower_type = 'external'
        expected_member_id = None
        expected_borrower_id = borrower_db_id
        expected_loan_amount = 1500

        self.assertEqual(loans['borrower_type'], expected_borrower_type)
        self.assertEqual(loans['member_id'], expected_member_id)
        self.assertEqual(loans['borrower_id'], expected_borrower_id)
        self.assertEqual(loans['amount'], expected_loan_amount)

    def  test_create_repayment_records_payment_and_allocation(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Kano','2026-03-26')
                    """)

        member_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO loans(loan_id, borrower_type, member_id, amount, date_issued, status)
                        VALUES('L001', 'member', ?, 2000, '2026-08-18', 'open')        
                """, (member_db_id,))

        member_loan_db_id = self.cursor.lastrowid

        repayment_amount = 500.0

        allocations =  [("L001", 500)]

        repayment_db_id = create_repayment(self.conn, repayment_amount, allocations)

        repayment = self.cursor.execute("""
                            SELECT id, amount
                            FROM repayments
                            WHERE id = ?      
                    """, (repayment_db_id,)).fetchone()

        repayment_allocations = self.conn.execute("""
                            SELECT repayment_id, loan_id, amount
                            FROM repayment_allocations
                            WHERE repayment_id = ?
                    """, (repayment_db_id,)).fetchone()

        self.assertIsNotNone(repayment)
        self.assertEqual(repayment['amount'], repayment_amount)
        
        self.assertIsNotNone(repayment_allocations)
        self.assertEqual(repayment_allocations['repayment_id'], repayment_db_id)
        self.assertEqual(repayment_allocations['loan_id'], member_loan_db_id)
        self.assertEqual(repayment_allocations['amount'], repayment_amount)

    def test_invalid_repayment_rollback(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Lebo','2026-09-13')
                    """)

        member_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO loans(loan_id, borrower_type, member_id, amount, date_issued, status)
                        VALUES('L001', 'member', ?, 800, '2026-08-18', 'open')        
                """, (member_db_id,))
        
        self.conn.commit()

        amount = 250
        allocations = [('L001', None)]

        with self.assertRaises(sqlite3.IntegrityError):
            create_repayment(self.conn, amount, allocations)

        repayment = self.conn.execute("""
                        SELECT COUNT(*)
                        FROM repayments
                    """).fetchone()[0]

        repayment_allocations  = self.conn.execute("""
                                    SELECT COUNT(*)
                                    FROM repayment_allocations
                                """).fetchone()[0]

        member = self.conn.execute("""
                                        SELECT name
                                        FROM members
                            """).fetchone()
        
        loan = self.conn.execute("""
                                        SELECT loan_id
                                        FROM loans
                            """).fetchone()

        expected_name = 'Lebo'
        expected_loan_id = 'L001'

        self.assertEqual(repayment, 0)
        self.assertEqual(repayment_allocations, 0)
        self.assertEqual(member['name'], expected_name)
        self.assertEqual(loan['loan_id'], expected_loan_id)

    def test_create_payment_rejects_empty_repayment_allocations(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)

        member_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO loans(loan_id, borrower_type, member_id, amount, date_issued, status)
                        VALUES('L001', 'member', ?, 800, '2026-08-18', 'open')        
                """, (member_db_id,))

        self.conn.commit()

        repayment_amount = 270
        repayment_allocations = []

        with self.assertRaises(ValueError):
            create_repayment(self.conn, repayment_amount, repayment_allocations)

        repayment_records = self.cursor.execute("""
                                SELECT COUNT(*)
                                FROM repayments
                        """).fetchone()[0]
                
        repayment_allocations_records = self.cursor.execute("""
                                                SELECT COUNT(*)
                                                FROM repayment_allocations
                                        """).fetchone()[0]

        self.assertEqual(repayment_records, 0)
        self.assertEqual(repayment_allocations_records, 0)

    def test_add_contribution_current_behavior(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)
        
        expected_member_db_id = self.cursor.lastrowid
        
        self.conn.commit()

        with patch('builtins.input', side_effect=["M001", "200"]):
            add_contribution(self.conn)

        contributions = self.cursor.execute("""
                                    SELECT member_id, amount
                                    FROM contributions
                                """).fetchall()[0]
        
        contributions_recorded = self.cursor.execute("""
                                    SELECT COUNT(*)
                                    FROM contributions
                                """).fetchone()[0]

        expected_amount = 200.0
        expected_contributions_count = 1

        self.assertEqual(expected_member_db_id, contributions['member_id'])
        self.assertEqual(expected_amount, contributions['amount'])
        self.assertEqual(expected_contributions_count, contributions_recorded)
        
    def test_add_contribution_invalid_member_then_valid_member(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)

        expected_member_db_id = self.cursor.lastrowid
        
        self.conn.commit()

        with patch('builtins.input', side_effect=["M002", "M001", "200"]) as mock_input:
            with patch('builtins.print') as mock_print:
                add_contribution(self.conn)

        contributions = self.cursor.execute("""
                                    SELECT member_id, amount
                                    FROM contributions
                                """).fetchall()[0]
        
        contributions_recorded = self.cursor.execute("""
                                    SELECT COUNT(*)
                                    FROM contributions
                                """).fetchone()[0]

        expected_amount = 200.0
        expected_contributions_count = 1
        expected_call_count =3

        self.assertEqual(expected_member_db_id, contributions['member_id'])
        self.assertEqual(expected_amount, contributions['amount'])
        self.assertEqual(expected_contributions_count, contributions_recorded)
        self.assertEqual(expected_call_count, mock_input.call_count)
        self.assertEqual(
            mock_print.call_args_list,
            [
                call('Member ID not found! Please try again.'),
                call('Contribution added successfully!')
            ]
        )  

    def test_add_contribution_member_id_normalization(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)
        
        expected_member_db_id = self.cursor.lastrowid
        
        self.conn.commit()

        with patch('builtins.input', side_effect=["  m001  ", "200"]):
            add_contribution(self.conn)

        contributions = self.cursor.execute("""
                                    SELECT member_id, amount
                                    FROM contributions
                                """).fetchall()[0]
        
        contributions_recorded = self.cursor.execute("""
                                    SELECT COUNT(*)
                                    FROM contributions
                                """).fetchone()[0]

        expected_amount = 200.0
        expected_contributions_count = 1

        self.assertEqual(expected_member_db_id, contributions['member_id'])
        self.assertEqual(expected_amount, contributions['amount'])
        self.assertEqual(expected_contributions_count, contributions_recorded)

    def test_get_member_db_id_with_valid_member(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)
        
        expected_member_db_id = self.cursor.lastrowid

        self.conn.commit()

        member_id = 'M001'

        returned_member_db_id = fetch_member_db_id(self.conn, member_id)

        self.assertEqual(returned_member_db_id, expected_member_db_id)

    def test_get_member_db_id_with_invalid_member(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)

        self.conn.commit()
        
        member_id = 'M999'
        
        expected_member_db_id = None

        returned_member_db_id = fetch_member_db_id(self.conn, member_id)

        self.assertEqual(returned_member_db_id, expected_member_db_id)

    def test_reject_contribution_amount_below_limit(self):
        amount = '0.0'

        with self.assertRaisesRegex(ValueError, 'Amount must be greater than R0, please try again!'):
            validate_contribution_amount(amount)

    def test_reject_invalid_contribution_amount_custom_message(self):
        amount = 'abc'
    
        with self.assertRaisesRegex(ValueError, 'Invalid amount. Please enter a numeric value!'):
            validate_contribution_amount(amount)

    def test_accept_valid_contribution_amount(self):
        amount = '234.60'
        expected_amount = 234.6

        contribution_amount = validate_contribution_amount(amount)

        self.assertEqual(expected_amount, contribution_amount)

    def test_valid_member_db_id(self):
        
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)

        expected_member_db_id = self.cursor.lastrowid

        self.conn.commit()

        with patch('builtins.input', return_value="M001"):
            member_db_id = ask_member_db_id(self.conn)

        self.assertEqual(member_db_id, expected_member_db_id) 

    def test_reprompts_after_empty_member_id(self):
        
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)

        expected_member_db_id = self.cursor.lastrowid

        self.conn.commit()

        with patch('builtins.input', side_effect=[' ', 'M001']) as mock_input:
            with patch('builtins.print') as mock_print:
                member_db_id = ask_member_db_id(self.conn)

        self.assertEqual(member_db_id, expected_member_db_id) 
        self.assertEqual(mock_input.call_count, 2)
        mock_print.assert_called_once_with('Member ID cannot be empty! Please try again.')

    def test_reprompts_after_member_id_no_tfound(self):
        create_tables(self.conn)

        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)

        expected_member_db_id = self.cursor.lastrowid

        self.conn.commit()

        with patch('builtins.input', side_effect=['M999', 'M001']) as mock_input:
            with patch('builtins.print') as mock_print:
                member_db_id = ask_member_db_id(self.conn)

        self.assertEqual(member_db_id, expected_member_db_id) 
        self.assertEqual(mock_input.call_count, 2)
        mock_print.assert_called_once_with('Member ID not found! Please try again.')

    def test_invalid_amount_then_valid_amount_in_full_function(self):
        create_tables(self.conn)
        
        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)
        
        expected_member_db_id = self.cursor.lastrowid
        
        self.conn.commit()

        with patch('builtins.input', side_effect=['M001', 'abc', '200']) as mock_input:
            with patch('builtins.print') as mock_print:
                add_contribution(self.conn)

        expected_contribution_amount = 200.0
        expected_contributions_count = 1

        number_of_contributions = self.cursor.execute("""
                    SELECT COUNT(*)
                    FROM contributions
            """).fetchone()[0]
        
        contributions = self.cursor.execute("""
                    SELECT member_id, amount
                    FROM contributions
            """).fetchall()[0]

        self.assertEqual(mock_input.call_count, 3)
        self.assertEqual(number_of_contributions, expected_contributions_count)
        self.assertEqual(contributions['amount'], expected_contribution_amount)
        self.assertEqual(contributions['member_id'], expected_member_db_id)
        self.assertEqual(
            mock_print.call_args_list,
            [
                call('Invalid amount. Please enter a numeric value!'),
                call('Contribution added successfully!')]
        )

    def test_add_contribution_database_error_rollback(self):
        create_tables(self.conn)
        
        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)
        
        expected_member_db_id = self.cursor.lastrowid
        
        self.conn.commit()

        self.cursor.execute("""
                CREATE TRIGGER insert_contribution
                BEFORE INSERT ON contributions
                BEGIN
                    SELECT RAISE(ABORT, 'Simulated contribution failure');
                END;
        """)

        database = Mock(wraps=self.conn)

        with patch('builtins.input', side_effect=["M001", "215"]) as mock_input:
            with self.assertRaisesRegex(sqlite3.IntegrityError, 'Simulated contribution failure'):
                add_contribution(database) 

        member_name = 'Mosa'

        members = self.cursor.execute("""
                SELECT id, name
                FROM members
            """).fetchall()[0]

        members_count = self.cursor.execute("""
                SELECT COUNT(*)
                FROM members    
            """).fetchone()[0]

        contributions_count = self.cursor.execute("""
                SELECT COUNT(*)
                FROM contributions
            """).fetchone()[0]

        database.rollback.assert_called_once()
        self.assertEqual(mock_input.call_count, 2)
        self.assertEqual(members_count, 1)
        self.assertEqual(contributions_count, 0)
        self.assertEqual(members["id"], expected_member_db_id)
        self.assertEqual(members["name"], member_name)

    def test_valid_insert_contributions(self):
        create_tables(self.conn)
        
        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)
        
        member_db_id = self.cursor.lastrowid
        
        self.conn.commit()

        amount = 250

        date = '2026-09-01'

        insert_contribution(self.conn, member_db_id, amount, date)

        contributions = self.cursor.execute("""
                SELECT member_id, amount, date
                FROM contributions            
        """).fetchone()

        contributions_count = self.cursor.execute("""
                SELECT COUNT(*)
                FROM contributions            
        """).fetchone()[0]

        self.assertEqual(contributions['member_id'], member_db_id)        
        self.assertEqual(contributions['amount'], amount)        
        self.assertEqual(contributions['date'], date)  
        self.assertEqual(contributions_count, 1)  
         
    def test_insert_contributions_rollback(self):
        create_tables(self.conn)
        
        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)
        
        member_db_id = self.cursor.lastrowid
        
        self.conn.commit()

        amount = 250

        date = '2026-09-01'

        member_name  = 'Mosa' 

        self.cursor.execute("""
                CREATE TRIGGER insert_contribution
                BEFORE INSERT ON contributions
                BEGIN
                    SELECT RAISE(ABORT, 'Simulated contribution failure');
                END;
        """)

        database = Mock(wraps=self.conn)

        with self.assertRaisesRegex(sqlite3.IntegrityError, 'Simulated contribution failure'):
            insert_contribution(database, member_db_id, amount, date)

        contributions_count = self.cursor.execute("""
                SELECT COUNT(*)
                FROM contributions            
        """).fetchone()[0]

        members = self.cursor.execute("""
                        SELECT id, name
                        FROM members
                    """).fetchall()[0]

        database.rollback.assert_called_once()
        self.assertEqual(contributions_count, 0)
        self.assertEqual(members["id"], member_db_id)
        self.assertEqual(members["name"], member_name)

    def test_member_with_outstanding_loan(self):
        create_tables(self.conn)
        
        self.cursor.execute("""
                        INSERT INTO members(member_id, name, date_joined)
                        VALUES('M001', 'Mosa','2026-09-13')
                    """)
        
        member_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO loans(loan_id, borrower_type, member_id, amount, date_issued, status)
                        VALUES('L001', 'member', ?, 4500, '2026-06-18', 'open')        
                """, (member_db_id,))
        
        self.conn.commit()
        
        result = fetch_borrowers_with_outstanding_loans(self.conn, 'members', 'member')

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["db_id"], member_db_id)
        self.assertEqual(result[0]["member_id"], "M001")
        self.assertEqual(result[0]["name"], "Mosa")

    def test_external_borrower_with_outstanding_loan(self):
        create_tables(self.conn)
        
        self.cursor.execute("""
                        INSERT INTO borrowers(borrower_id, name)
                        VALUES('B001', 'Kano')
                    """)
        
        borrower_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO loans(loan_id, borrower_type, borrower_id, amount, date_issued, status)
                        VALUES('L001', 'external', ?, 4500, '2026-06-18', 'open')        
                """, (borrower_db_id,))
        
        self.conn.commit()
        
        result = fetch_borrowers_with_outstanding_loans(self.conn, 'borrowers', 'borrower')

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["db_id"], borrower_db_id)
        self.assertEqual(result[0]["borrower_id"], "B001")
        self.assertEqual(result[0]["name"], "Kano")

    def test_borrower_with_fully_repaid_loan(self):
        create_tables(self.conn)
        
        self.cursor.execute("""
                        INSERT INTO borrowers(borrower_id, name)
                        VALUES('B001', 'Kano')
                    """)
        
        borrower_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO loans(loan_id, borrower_type, borrower_id, amount, date_issued, status)
                        VALUES('L001', 'external', ?, 4500, '2026-06-18', 'open')        
                """, (borrower_db_id,))
        
        loan_db_id = self.cursor.lastrowid
        
        self.cursor.execute("""
                        INSERT INTO repayments(repayment_id, amount, date)
                        VALUES('R001', 4500, '2026-07-09')        
                """)
        
        repayment_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO repayment_allocations(repayment_id, loan_id, amount)
                        VALUES(?, ?, 4500)        
                """, (repayment_db_id, loan_db_id))

        self.conn.commit()

        result = fetch_borrowers_with_outstanding_loans(self.conn, 'borrowers', 'borrower')

        self.assertEqual(len(result), 0)

    def test_borrower_with_multiple_loans_outstanding(self):
        create_tables(self.conn)
        
        self.cursor.execute("""
                        INSERT INTO borrowers(borrower_id, name)
                        VALUES('B001', 'Kano')
                    """)
        
        borrower_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO loans(loan_id, borrower_type, borrower_id, amount, date_issued, status)
                        VALUES('L001', 'external', ?, 4500, '2026-06-18', 'open')        
                """, (borrower_db_id,))

        first_loan_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO loans(loan_id, borrower_type, borrower_id, amount, date_issued, status)
                        VALUES('L002', 'external', ?, 2000, '2026-07-01', 'open')        
                """, (borrower_db_id,))
        
        second_loan_db_id = self.cursor.lastrowid
        
        self.cursor.execute("""
                        INSERT INTO repayments(repayment_id, amount, date)
                        VALUES('R001', 4500, '2026-07-09')        
                """)

        first_repayment_db_id = self.cursor.lastrowid
        
        self.cursor.execute("""
                        INSERT INTO repayments(repayment_id, amount, date)
                        VALUES('R002', 500, '2026-07-19')        
                """)
        
        second_repayment_db_id = self.cursor.lastrowid

        self.cursor.execute("""
                        INSERT INTO repayment_allocations(repayment_id, loan_id, amount)
                        VALUES(?, ?, 4500)        
                """, (first_repayment_db_id, first_loan_db_id))

        self.cursor.execute("""
                        INSERT INTO repayment_allocations(repayment_id, loan_id, amount)
                        VALUES(?, ?, 500)        
                """, (second_repayment_db_id, second_loan_db_id))
        
        self.conn.commit()

        result = fetch_borrowers_with_outstanding_loans(self.conn, 'borrowers', 'borrower')

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['borrower_id'], 'B001')
        self.assertEqual(result[0]['name'], 'Kano')