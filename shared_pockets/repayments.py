import sqlite3

from datetime import datetime

from shared_pockets.money import (
    parse_amount,
    format_amount
)
from shared_pockets.ui import (
    print_separator,
    retry_until_valid,
)
from shared_pockets.config import BORROWER_CONFIGS
from shared_pockets.db import generate_id
from shared_pockets.loans import close_fully_repaid_loans

def add_repayment(conn):
    while True:
        
        repayment_choice = ask_repayment_choice()

        if repayment_choice == 3:
            break

        try:
            record_repayment(conn, BORROWER_CONFIGS[repayment_choice])

        except sqlite3.Error as e:
            print(f"Database error: {e}")

def ask_repayment_choice():
    while True:
        try:
            repayment_choice = prompt_repayment_choice()

            if repayment_choice < 1 or repayment_choice > 3:
                print("Invalid selection. Please choose an option between 1 and 3.")
                continue

            else:
                break

        except ValueError:
            print("Invalid input, please try again!")
            continue

    return repayment_choice

def prompt_repayment_choice():
    repayment_choice = int(input("Select borrower type: \n1. Member Repayment \n2. External Borrower Repayment \n3. Close\n").strip())

    return repayment_choice
    
def record_repayment(conn, borrower_config):
    while True:
        try:
            borrowers_with_outstanding_loans = require_borrowers_with_outstanding_loans(conn, borrower_config)
            
        except ValueError as e:
            print(e)
            break
        
        display_borrowers_with_outstanding_loans(borrowers_with_outstanding_loans, borrower_config)

        borrower_id = ask_repayment_borrower_id(borrower_config)

        if borrower_id == '0':
            break

        try:
            borrower_outstanding_loans = require_outstanding_loans(conn, borrower_config, borrower_id)
        
        except ValueError as e:
            print(e)
            continue
        
        process_repayment(conn, borrower_outstanding_loans)
        break

def require_borrowers_with_outstanding_loans(conn, borrower_config):
    borrowers_with_outstanding_loans = fetch_borrowers_with_outstanding_loans(conn, borrower_config['table_name'], borrower_config['singular_name'])
    
    if not borrowers_with_outstanding_loans:
        raise ValueError(f"There are no {borrower_config['table_name']} with outstanding loans.")

    return borrowers_with_outstanding_loans

def fetch_borrowers_with_outstanding_loans(conn, table_name, singular_name):

    query = f"""SELECT {table_name}.id as 'db_id', {table_name}.{singular_name}_id as '{singular_name}_id', {table_name}.name as 'name'
                        FROM {table_name}
                        WHERE EXISTS (
                            SELECT 1
                            FROM loans
                            LEFT JOIN repayment_allocations
                                on loans.id = repayment_allocations.loan_id
                            WHERE loans.{singular_name}_id = {table_name}.id
                            GROUP BY loans.id, loans.amount_cents
                            HAVING loans.amount_cents - COALESCE(SUM(repayment_allocations.amount_cents), 0) > 0
                            )"""

    outstanding_loans = conn.execute(query).fetchall()

    return outstanding_loans

def display_borrowers_with_outstanding_loans(borrowers_with_outstanding_loans, borrower_config):
    print(f"AVAILABLE {borrower_config['display_label']}: \n{borrower_config['singular_name'].capitalize() + ' ID' :<12}{'Name':<17}")

    print_separator(45)

    for row in borrowers_with_outstanding_loans:
        borrower_id = row[f"{borrower_config['singular_name']}_id"]
        name = row["name"]
        print(f"{borrower_id:<12}{name:<17}")

def ask_repayment_borrower_id(borrower_config):
    while True:
        borrower_id = prompt_repayment_borrower_id(borrower_config)  

        if not borrower_id:
            print(f"{borrower_config['singular_name'].capitalize()} ID cannot be blank, please try again!")
            continue

        break

    return borrower_id

def prompt_repayment_borrower_id(borrower_config):
    borrower_id = input(f"Enter {borrower_config['singular_name'].capitalize()} ID or Enter '0' to go back: ").strip().capitalize()

    return borrower_id  

def require_outstanding_loans(conn, borrower_config, borrower_id):
    borrower_outstanding_loans = fetch_outstanding_loans(conn, borrower_config['table_name'], borrower_config['singular_name'], borrower_id)

    if not borrower_outstanding_loans:
        raise ValueError(f"{borrower_config['singular_name'].capitalize()} ID '{borrower_id}' has no outstanding loans, please try again!")
    
    return borrower_outstanding_loans

def fetch_outstanding_loans(conn, table_name, singular_name, borrower_id):
    query = f"""SELECT loans.loan_id AS 'loan_id', loans.amount_cents AS 'original', COALESCE((SUM(repayment_allocations.amount_cents)), 0) AS 'repaid', loans.amount_cents - COALESCE(SUM(repayment_allocations.amount_cents), 0) AS 'outstanding', loans.date_issued as 'date', {table_name}.id as 'db_id', {table_name}.name as 'name'
                FROM loans
                JOIN {table_name}    
                    ON loans.{singular_name}_id = {table_name}.id
                LEFT JOIN repayment_allocations
                    ON loans.id = repayment_allocations.loan_id	
                WHERE {table_name}.{singular_name}_id = ?
                GROUP BY loans.id, loans.loan_id, loans.amount_cents, loans.date_issued
                HAVING loans.amount_cents - COALESCE(SUM(repayment_allocations.amount_cents), 0) > 0
                ORDER BY loans.date_issued ASC, loans.id ASC"""

    borrower_outstanding_loans = conn.execute(query, (borrower_id,)).fetchall()

    return borrower_outstanding_loans

def process_repayment(conn, loans):
    outstanding_balance = display_loans_and_calc_balance(loans)
    
    loan_borrower = loans[0]["name"]
    
    repayment_amount = retry_until_valid(validate_repayment_amount,loan_borrower, outstanding_balance)
    
    allocations = allocate_repayment(repayment_amount, loans)
    
    create_repayment(conn, repayment_amount, allocations)
    
    print("Repayment successfully logged!")

def display_loans_and_calc_balance(loans):
    print(f"{'Loan Id':<10}{'Original':<17}{'Repaid':<19}{'Outstanding':<17}{'Date':<17}")
    print_separator(75)
    
    outstanding_balance = 0

    for loan in loans:
        loan_id = loan["loan_id"]
        original_loan_amount = loan["original"]
        repaid_amount = loan["repaid"]
        outstanding_amount = loan["outstanding"]
        outstanding_balance += outstanding_amount
        date_issued = loan["date"]
    
        print(f"{loan_id:<10}{format_amount(original_loan_amount):<17}{format_amount(repaid_amount):<17}{format_amount(outstanding_amount):<17}{date_issued:<17}")

    return outstanding_balance

def prompt_repayment_amount(borrower_name):
    return input(f"Enter the amount {borrower_name} is repaying: ").strip()

def validate_repayment_amount(borrower_name, outstanding_balance_cents):
    amount_text = prompt_repayment_amount(borrower_name)
    amount_cents = parse_amount(amount_text)

    if amount_cents > outstanding_balance_cents:
        raise ValueError(f"Repayment amount cannot be greater than {format_amount(outstanding_balance_cents)}, please try again!")

    return amount_cents

def allocate_repayment(amount_cents, loans):
    remaining_payment = amount_cents
    allocations = []
    
    for loan in loans:
        outstanding = loan["outstanding"]
    
        if remaining_payment >= outstanding:
            repaid_amount = outstanding
            remaining_payment -= outstanding 
        else:
            repaid_amount = remaining_payment
            remaining_payment = 0
    
        recorded_allocations = (loan["loan_id"], repaid_amount)
        allocations.append(recorded_allocations)
    
        if  remaining_payment == 0:
            break

    return allocations

def create_repayment(conn, amount_cents, allocations, date_paid=None):
    try: 
        if not allocations:
            raise ValueError("Allocations list cannot be empty!")

        repayment_id = generate_id(conn, "repayments", "repayment_id", "R")

        if date_paid is None:
            date_paid = datetime.now().strftime("%Y-%m-%d")

        query = """INSERT INTO repayments(amount_cents, repayment_id, date) VALUES(?, ?, ?)"""
        
        cursor = conn.execute(query, (amount_cents, repayment_id, date_paid))
            
        repayment_db_id = cursor.lastrowid
        
        for allocation in allocations:
            allocation_loan_id, allocation_repaid_amount = allocation

            query = """SELECT id as "db_id" FROM loans WHERE loan_id = ? """
            cursor = conn.execute(query, (allocation_loan_id,))
        
            loan = cursor.fetchone()
            loan_db_id = loan["db_id"]

            query = """ INSERT INTO repayment_allocations(repayment_id, loan_id, amount_cents) VALUES(?, ?, ?) """
            conn.execute(query, (repayment_db_id, loan_db_id, allocation_repaid_amount))
        
        close_fully_repaid_loans(conn)
        
        conn.commit()
        return repayment_db_id

    except sqlite3.Error:
        conn.rollback() 
        raise

def view_repayments(conn):
    cursor = conn.execute("""
                    SELECT repayment_id as "repayment_id", amount_cents as "amount", date as "date"
                    FROM repayments
                """)
    repayments = cursor.fetchall()
    print(f"{'Repayment ID':<15}{'Date':<17}{'Amount'}")
    for payment in repayments:
        repayment_id = payment["repayment_id"]
        amount_cents = payment["amount"]
        date_paid = payment["date"]
        print(f"{repayment_id:<15}{date_paid:<17}{format_amount(amount_cents):<17}")

    while True:
        try:
            menu_choice = int(input("\nWould you like to see allocations for a particular repayment? \n1. Yes \n2. No \n").strip())

            if menu_choice == 1:
                while True:
                    selected_id = input("Enter the Repayment ID: ").strip().capitalize()

                    cursor = conn.execute("""
                            SELECT loans.loan_id as "loan_id", repayment_allocations.amount_cents as "amount", repayments.repayment_id as "repayment_id", repayments.amount_cents as "repayment_amount", repayments.date as "date"
                            FROM repayment_allocations
                            JOIN loans
                                ON repayment_allocations.loan_id = loans.id
                            JOIN repayments
                                ON repayment_allocations.repayment_id = repayments.id
                            WHERE repayments.repayment_id = ?
                    """, (selected_id,))

                    allocations = cursor.fetchall()

                    if not allocations:
                        print(f"Repayment ID '{selected_id}' does not exist, please try again!")
                        continue
                    else:
                        repayment_amount = allocations[0]["repayment_amount"]
                        date_paid = allocations[0]["date"]

                        print(f"Repayment: {format_amount(repayment_amount)} \nDate: {date_paid} \n")

                        print(f"{'Loan ID':<10}{'Amount'}")
                        for allocation in allocations:
                            loan_id = allocation["loan_id"]
                            amount_cents = allocation["amount"]
                            print(f"{loan_id:<10}{format_amount(amount_cents):<17}")
                    break
                break
            if menu_choice == 2:
                break
            else:
                print("Invalid selection, please try again!")
        except ValueError:
            print("Please enter either '1' or '2'!")
            continue
        break