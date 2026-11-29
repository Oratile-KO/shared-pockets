import sqlite3
from dataclasses import dataclass, field
from datetime import date
from shared_pockets.ui import (
    print_separator,
    retry_until_valid,
    validate_menu_selection,
)
from shared_pockets.db import generate_id
from shared_pockets.config import BORROWER_CONFIGS

@dataclass
class LoanDraft:
    borrower_type: str
    name: str
    amount: float
    borrower_db_id: int | None = None
    date_issued: date = field(default_factory=date.today)

BORROWER_MENU_OPTIONS = [1, 2, 3]
EXTERNAL_MENU_OPTIONS = [1, 2, 3]
LOAN_REVIEW_OPTIONS = [1, 2, 3, 4]

def fetch_borrowers(conn, borrower_config):
    query = f"""SELECT {borrower_config['singular_name']}_id as "{borrower_config['singular_name']}_id", name as "name" 
                FROM {borrower_config['table_name']}"""
    
    existing_borrowers = conn.execute(query).fetchall()

    return existing_borrowers

def require_borrowers(conn, borrower_config):
    borrowers = fetch_borrowers(conn, borrower_config)

    if not borrowers:
        raise ValueError(f"No {borrower_config['table_name']} have been added yet.")
    
    return borrowers

def display_borrowers(conn, borrower_config):
    borrowers = require_borrowers(conn, borrower_config)
    
    print(f"{borrower_config['singular_name'].capitalize() + ' ID':<13}{'Name':<15}")
    print_separator(25)

    for row in borrowers:
        borrower_id = row[f"{borrower_config['singular_name']}_id"]
        name = row["name"]
        print(f"{borrower_id:<13}{name:<15}")

def prompt_borrower_id(borrower_config): 
    return input(f"Enter {borrower_config['singular_name'].capitalize()} ID of {borrower_config['singular_name']} taking a loan: ").strip().capitalize()

def require_borrower_record(conn, borrower_id, borrower_config):
    query = f"""
                SELECT id as "db_id", {borrower_config['singular_name']}_id as "{borrower_config['singular_name']}_id", name as "name"
                FROM {borrower_config['table_name']}
                WHERE {borrower_config['singular_name']}_id = ?
            """

    borrower_record = conn.execute(query, (borrower_id,)).fetchone()

    if borrower_record is None:
        raise ValueError(f"{borrower_config['singular_name'].capitalize()} ID '{borrower_id}' does not exist, please try again!")

    return borrower_record    

def ask_borrower_record(conn, borrower_config):
    borrower_id = prompt_borrower_id(borrower_config)

    borrower_record = require_borrower_record(conn, borrower_id, borrower_config)

    return borrower_record

def create_loan(conn, db_id, borrower_type, amount, date_issued):
    loan_id = generate_id(conn, "loans", "loan_id", "L")

    status = "open"

    if borrower_type == "member":
        member_id = db_id
        borrower_id = None

    elif borrower_type == "external":
        member_id = None
        borrower_id = db_id

    else:
        raise ValueError("Invalid Borrower Type")

    query = """INSERT INTO loans(member_id, borrower_id, borrower_type, amount, loan_id, date_issued, status) VALUES( ?, ?, ?, ?, ? , ?, ?)"""

    conn.execute(query, (member_id, borrower_id, borrower_type, amount, loan_id, date_issued, status))

    return loan_id

def prompt_loan_amount(name):
    return input(f"Enter the amount {name} would like to borrow: ").strip()

def validate_loan_amount(amount):
    try:
        loan_amount = float(amount)

    except ValueError as e:
        raise ValueError("Invalid input. Please enter a numeric number.") from e

    if loan_amount <= 0:
        raise ValueError("Loan amount must be greater than R0, please try again!")

    return loan_amount

def ask_loan_amount(name):
    amount = prompt_loan_amount(name)
    
    return validate_loan_amount(amount)

def prompt_external_choice():
    return input("Is the external borrower new or existing? \n1. New Borrower \n2. Existing Borrower \n3. Close \n").strip()

def prompt_new_borrower_name():
    return input("Enter borrower name: ").strip().capitalize()

def ask_new_borrower_name():
    name = prompt_new_borrower_name()

    if not name:
        raise ValueError("External borrower name cannot be empty, please try again!")

    return name

def insert_borrower(conn, name):
    borrower_id = generate_id(conn, "borrowers", "borrower_id", "B")

    cursor = conn.execute("""
            INSERT INTO borrowers(name, borrower_id)
            VALUES(?, ?)
            """, (name, borrower_id))
    
    return cursor.lastrowid

def prompt_borrower_choice():  
    return input("Please select borrower type: \n1. Member \n2. External Borrower \n3. Close\n").strip()

def display_loan_draft_summary(loan): 
    print_separator(30)
    print("\tLOAN SUMMARY")
    print_separator(30)
    print(f"\nBORROWER TYPE:\t{loan.borrower_type} \nBORROWER:\t{loan.name} \nAMOUNT:\t\tR{loan.amount:.2f} \nDATE ISSUED:\t{loan.date_issued:%d %b %Y}\n")
    print_separator(30)

def prompt_review_choice(loan):
    display_loan_draft_summary(loan)
    return input(f"\nYou are about to issue a loan: \n1. Confirm loan \n2. Change borrower \n3. Change amount \n4. Cancel \n")

def draft_loan_for_existing_borrower(conn, borrower_choice):
    config = BORROWER_CONFIGS[borrower_choice]

    display_borrowers(conn, config)

    borrower = retry_until_valid(ask_borrower_record, conn, config)
    
    borrower_db_id = borrower["db_id"]

    borrower_type = config["borrower_type"]

    amount = retry_until_valid(ask_loan_amount, borrower["name"])

    return LoanDraft(borrower_type, borrower["name"], amount, borrower_db_id)

def draft_loan_for_external_borrower(conn, borrower_choice):
    config = BORROWER_CONFIGS[borrower_choice]

    while True:
        try:
            external_choice = validate_menu_selection(prompt_external_choice, EXTERNAL_MENU_OPTIONS)

        except ValueError as e:
            print(e)
            continue

        if external_choice == 3:
            return None

        elif external_choice == 1:
            first_time_external_borrower_name = retry_until_valid(ask_new_borrower_name)

            amount = retry_until_valid(ask_loan_amount, first_time_external_borrower_name)

            return LoanDraft(config["borrower_type"], first_time_external_borrower_name, amount)

        else:
           return draft_loan_for_existing_borrower(conn, borrower_choice)

def edit_draft_borrower(conn, loan_draft, borrower_choice):
    config = BORROWER_CONFIGS[borrower_choice]

    if loan_draft.borrower_type == "external" and loan_draft.borrower_db_id is None:
        loan_draft.name = retry_until_valid(ask_new_borrower_name)

    else:
        display_borrowers(conn, config)
        borrower = retry_until_valid(ask_borrower_record, conn, config)

        loan_draft.name = borrower["name"]
        loan_draft.borrower_db_id = borrower["db_id"]

def edit_draft_amount(loan_draft):
    loan_draft.amount = retry_until_valid(ask_loan_amount, loan_draft.name)

def review_loan_draft(conn, loan_draft, borrower_choice):
    while True:
        review_choice = retry_until_valid(validate_menu_selection, lambda: prompt_review_choice(loan_draft), LOAN_REVIEW_OPTIONS)

        if review_choice == 1:
            return loan_draft

        elif review_choice == 2:
            edit_draft_borrower(conn, loan_draft, borrower_choice)
            print("Borrower name updated successfully!")

        elif review_choice == 3:
            edit_draft_amount(loan_draft)
            print("Loan amount updated successfully!")

        elif review_choice == 4:
            print("Loan creation cancelled.")
            return None

def get_or_create_borrower_db_id(conn, confirmed_loan):
    if confirmed_loan.borrower_type == "external" and confirmed_loan.borrower_db_id is None:
        return insert_borrower(conn, confirmed_loan.name)

    return confirmed_loan.borrower_db_id

def display_loan_confirmation(loan_id, confirmed_loan):
    print_separator(30)
    print("\tLOAN SUMMARY")
    print_separator(30)
    print(f"\nLOAN ID:\t{loan_id} \nBORROWER TYPE:\t{confirmed_loan.borrower_type} \nBORROWER:\t{confirmed_loan.name} \nAMOUNT:\t\tR{confirmed_loan.amount:.2f} \nDATE ISSUED:\t{confirmed_loan.date_issued:%d %b %Y}\n")
    print_separator(30)
    print("\nLoan created successfully!\n")

def add_loan(conn):
    while True:
        try:
            borrower_choice = validate_menu_selection(prompt_borrower_choice, BORROWER_MENU_OPTIONS)

            if borrower_choice == 3:
                break

            if borrower_choice == 2:
                loan_draft = draft_loan_for_external_borrower(conn, borrower_choice)

                if loan_draft is None:
                    return

            else:
                loan_draft = draft_loan_for_existing_borrower(conn, borrower_choice)

            confirmed_loan = review_loan_draft(conn, loan_draft, borrower_choice)

            if confirmed_loan is None:
                continue

            try:
                borrower_db_id = get_or_create_borrower_db_id(conn, confirmed_loan)
                borrower_type = confirmed_loan.borrower_type
                amount = confirmed_loan.amount
                date_issued = confirmed_loan.date_issued

                loan_id = create_loan(conn, borrower_db_id, borrower_type, amount, date_issued)
                conn.commit()
                display_loan_confirmation(loan_id, confirmed_loan)

            except sqlite3.Error as e:
                conn.rollback()
                print(e)

        except ValueError as e:
            print(e)

def view_loans(conn):
   cursor = conn.execute("""
                SELECT loans.loan_id as "Loan ID", 
                    CASE
                        WHEN loans.borrower_type = 'member' THEN members.name
                        ELSE borrowers.name
                    END AS "Borrower", 
                loans.borrower_type as "Type", loans.amount as "Amount", loans.date_issued as "Date", loans.status as "Status"
                FROM loans
                LEFT JOIN members
                    ON loans.member_id = members.id
                LEFT JOIN borrowers
                    ON loans.borrower_id = borrowers.id
                """)
   print(f"{'Loan ID':<9}{'Borrower':<15}{'Type':<12}{'Amount':<16}{'Date':<15}{'Status':<6}")
   print_separator(75)
   for row in cursor:
       loan_id = row["Loan ID"]
       name = row["Borrower"]
       borrower_type = row["Type"]
       amount = row["Amount"]
       date_issued = row["Date"]
       status = row["Status"]
       print(f"{loan_id:<9}{name:<15}{borrower_type:<12}R{amount:<15,.2f}{date_issued:<15}{status:<6}")

def close_fully_repaid_loans(conn):
    conn.execute("""
                UPDATE loans
                SET status = 'closed'
                WHERE amount - COALESCE(
                (
                    SELECT SUM(repayment_allocations.amount)
                    FROM repayment_allocations
                    WHERE repayment_allocations.loan_id = loans.id
                    ),
                    0
                ) = 0;
            """)
