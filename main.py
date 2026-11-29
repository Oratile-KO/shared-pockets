from datetime import datetime, date
import sqlite3
from dataclasses import dataclass, field

def create_tables(conn):
    
    conn.execute("""
            CREATE TABLE IF NOT EXISTS members (
                id INTEGER PRIMARY KEY,
                member_id TEXT UNIQUE,
                name TEXT NOT NULL,
                date_joined DATE NOT NULL
            );
        """)
    conn.execute("""
                    CREATE TABLE IF NOT EXISTS contributions (
                    id INTEGER PRIMARY KEY,
                    member_id INTEGER,
                    amount REAL NOT NULL,
                    date DATE NOT NULL,
                    FOREIGN KEY (member_id) REFERENCES members(id)
            );
         """)
    conn.execute("""
                    CREATE TABLE IF NOT EXISTS borrowers (
                    id INTEGER PRIMARY KEY,
                    borrower_id TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL
            );
        """)
    conn.execute("""
                    CREATE TABLE IF NOT EXISTS loans (
                    id INTEGER PRIMARY KEY,
                    loan_id TEXT UNIQUE,
                    borrower_type TEXT NOT NULL,        
                    member_id INTEGER,
                    borrower_id INTEGER,
                    amount REAL NOT NULL,   
                    date_issued DATE NOT NULL,
                    status TEXT NOT NULL,
                    CHECK (
                        (borrower_type = 'member'
                            AND member_id IS NOT NULL
                            AND borrower_id IS NULL)
                        OR 
                        (borrower_type = 'external'
                            AND member_id IS NULL
                            AND borrower_id IS NOT NULL)
                    ),
                    FOREIGN KEY (member_id) REFERENCES members(id),
                    FOREIGN KEY (borrower_id) REFERENCES borrowers(id)
            );
        """)
    conn.execute("""
                    CREATE TABLE IF NOT EXISTS repayments (
                    id INTEGER PRIMARY KEY,
                    repayment_id TEXT UNIQUE,
                    amount REAL NOT NULL,
                    date DATE NOT NULL
            );
        """)
    conn.execute("""
                    CREATE TABLE IF NOT EXISTS repayment_allocations (
                    id INTEGER PRIMARY KEY,
                    repayment_id INTEGER,
                    loan_id INTEGER,
                    amount REAL NOT NULL,
                    FOREIGN KEY (repayment_id) REFERENCES repayments(id),
                    FOREIGN KEY (loan_id) REFERENCES loans(id)
            );
                """)

def generate_id(conn, table_name, singular_name, prefix):
    query = f"""SELECT MAX(CAST(SUBSTR({singular_name}, 2) AS INTEGER)) FROM {table_name}"""

    cursor = conn.execute(query)
    
    result = cursor.fetchone()
    
    if result[0] is None:
        max_number = 0
    else:
        max_number = result[0]
    
    return prefix + f"{max_number + 1:03}"
    
def add_member(conn):
    while True:
        name = input("Enter member name: ").strip().capitalize()

        if not name:
            print("Name cannot be empty!")
            continue
        
        else:
            while True:
                member_id = generate_id(conn, "members", "member_id", "M")
                date_joined = input("Enter date joined (YYYY-MM-DD): ").strip()
            
                try:
                    datetime.strptime(date_joined, "%Y-%m-%d")
            
                except ValueError:
                    print("Invalid date. Use YYYY-MM-DD.")
                    continue
                break

        conn.execute("""
            INSERT INTO members (member_id, name, date_joined)
            VALUES (?, ?, ?)
        """, (member_id, name, date_joined))

        conn.commit()
        print("Member successfully added!")
        break

def view_members(conn):
    cursor = conn.execute("""SELECT member_id as "member_id", name as "name" FROM members""")

    print(f"{'Member ID':<13}{'Name':<15}")
    print_separator(35)

    for row in cursor:
        member_id = row["member_id"]
        name = row["name"]
        print(f"{member_id:<13}{name:<15}")

def get_member_db_id(conn, member_id):

    member_db_id =  conn.execute(
            "SELECT id FROM members WHERE member_id = ?",
            (member_id,)
        ).fetchone()

    if member_db_id is None:
        return None
    
    return member_db_id[0]

def prompt_member_id(conn):
    while True:
        member_id = input("Enter Member ID of the member contributing: ").strip().capitalize()

        if not member_id:
            print("Member ID cannot be empty! Please try again.")
            continue

        result = get_member_db_id(conn, member_id)
    
        if result is None:
            print("Member ID not found! Please try again.")
            continue
    
        member_db_id = result
        break

    return member_db_id

def insert_contribution(conn, member_db_id, contribution_amount, contribution_date):
    try:
        conn.execute("""
            INSERT INTO contributions (member_id, amount, date)
            VALUES (?, ?, ?)
            """, (member_db_id, contribution_amount, contribution_date))

        conn.commit()
    
    except sqlite3.Error:
        conn.rollback()
        raise

def validate_contribution_amount(amount):
    try:
        contribution_amount = float(amount)

    except ValueError as e:
        raise ValueError("Invalid amount. Please enter a numeric value!") from e

    if contribution_amount <= 0:
        raise ValueError("Amount must be greater than R0, please try again!")
    
    return contribution_amount

def prompt_contribution_amount():
    while True:
        amount = input("Enter amount member is contributing: ").strip()

        try:
            contribution_amount = validate_contribution_amount(amount)
            break

        except ValueError as e:
            print(str(e))
            continue
        
    return contribution_amount

def add_contribution(conn):
    
    member_db_id = prompt_member_id(conn)
    
    contribution_amount = prompt_contribution_amount()

    contribution_date = datetime.now().strftime("%Y-%m-%d")

    insert_contribution(conn, member_db_id, contribution_amount, contribution_date)

    print("Contribution added successfully!")

def view_contributions(conn):
    cursor = conn.execute("""
            SELECT members.member_id, members.name, contributions.amount, contributions.date
            FROM members
            INNER JOIN contributions
                ON members.id = contributions.member_id;
                    """)
    print(f"{'Member ID':<12}{'Name':<15}{'Amount':<13}{'Date':<12}")
    for row in cursor:
        member_id = row[0]
        name = row[1]
        amount = row[2]
        date = row[3]
        print(f"{member_id:<12}{name:<15}R{amount:<12,.2f}{date:<12}")

def calc_member_total(conn):
    member_id = input("Enter Member ID: ").strip().capitalize()
    if not member_id:
        print("Member ID cannot be empty! Please try again.")
        return
    cursor = conn.execute("""
                SELECT members.member_id, members.name, SUM(contributions.amount) as member_total 
                FROM members
                LEFT JOIN contributions
	                ON members.id = contributions.member_id
                WHERE members.member_id = ?
                GROUP BY members.id
                        """, (member_id,))
    result = cursor.fetchone()
    if result is None:
        print(f"Member '{member_id}' does not exist!")

    elif result[2] is None:
        print(f"{result[1]} has not made any contributions yet.")

    else:
        print(f"The total for {result[1]} is R{result[2]:,.2f}")

def calc_group_total(conn):
    cursor = conn.execute("SELECT SUM(amount) FROM contributions")
    result = cursor.fetchone()
    if result[0] is None:
        print("No contributions have been made yet.")
        return
    else:
        print(f"The total group contribution is R{result[0]:,.2f}")

def print_separator(count):
    print("-" * count)

def has_members(conn):
    cursor = conn.execute("""
        SELECT EXISTS (
            SELECT 1 FROM members
        )
    """)
    return cursor.fetchone()[0]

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

def format_menu_options(valid_options): 
    if len(valid_options) == 1:
        return str(valid_options[0])

    return f"{', '.join(map(str, valid_options[:-1]))} or {valid_options[-1]}"

def get_borrower_menu_input():  
    return input("Please select borrower type: \n1. Member \n2. External Borrower \n3. Close\n").strip()

def loan_draft_summary(loan): 
    print_separator(30)
    print("\tLOAN SUMMARY")
    print_separator(30)
    print(f"\nBORROWER TYPE:\t{loan.borrower_type} \nBORROWER:\t{loan.name} \nAMOUNT:\t\tR{loan.amount:.2f} \nDATE ISSUED:\t{loan.date_issued:%d %b %Y}\n")
    print_separator(30)

def get_loan_confirmation_input(loan):
    loan_draft_summary(loan)
    return input(f"\nYou are about to issue a loan: \n1. Confirm loan \n2. Change borrower \n3. Change amount \n4. Cancel \n")

def build_invalid_input_message(valid_options):
    formatted_message = format_menu_options(valid_options)

    return f"Invalid input, please enter {formatted_message}!"

def validate_menu_selection(get_menu_input, valid_options):
    try:
        selected_choice = int(get_menu_input())

    except ValueError:  
        raise ValueError(build_invalid_input_message(valid_options))

    if selected_choice not in valid_options:
        raise ValueError(build_invalid_input_message(valid_options))
    
    return selected_choice

def get_existing_borrowers(conn, borrower_config):
    query = f"""SELECT {borrower_config['singular_name']}_id as "{borrower_config['singular_name']}_id", name as "name" 
                FROM {borrower_config['table_name']}"""
    
    existing_borrowers = conn.execute(query).fetchall()

    return existing_borrowers

def validate_existing_borrowers(conn, borrower_config):
    borrowers = get_existing_borrowers(conn, borrower_config)

    if not borrowers:
        raise ValueError(f"No {borrower_config['table_name']} have been added yet.")
    
    return borrowers

def display_borrowers(conn, borrower_config):
    borrowers = validate_existing_borrowers(conn, borrower_config)
    
    print(f"{borrower_config['singular_name'].capitalize() + ' ID':<13}{'Name':<15}")
    print_separator(25)

    for row in borrowers:
        borrower_id = row[f"{borrower_config['singular_name']}_id"]
        name = row["name"]
        print(f"{borrower_id:<13}{name:<15}")
    
def get_borrower_id(borrower_config): 
    return input(f"Enter {borrower_config['singular_name'].capitalize()} ID of {borrower_config['singular_name']} taking a loan: ").strip().capitalize()

def validate_borrower_record(conn, borrower_id, borrower_config):
    query = f"""
                SELECT id as "db_id", {borrower_config['singular_name']}_id as "{borrower_config['singular_name']}_id", name as "name"
                FROM {borrower_config['table_name']}
                WHERE {borrower_config['singular_name']}_id = ?
            """

    borrower_record = conn.execute(query, (borrower_id,)).fetchone()

    if borrower_record is None:
        raise ValueError(f"{borrower_config['singular_name'].capitalize()} ID '{borrower_id}' does not exist, please try again!")

    return borrower_record    

def get_valid_borrower_record(conn, borrower_config):
    borrower_id = get_borrower_id(borrower_config)

    borrower_record = validate_borrower_record(conn, borrower_id, borrower_config)

    return borrower_record

def get_loan_amount(name):
    return input(f"Enter the amount {name} would like to borrow: ").strip()

def validate_loan_amount(amount):
    try:
        loan_amount = float(amount)

    except ValueError as e:
        raise ValueError("Invalid input. Please enter a numeric number.") from e

    if loan_amount <= 0:
        raise ValueError("Loan amount must be greater than R0, please try again!")

    return loan_amount

def get_valid_loan_amount(name):
    amount = get_loan_amount(name)
    
    return validate_loan_amount(amount)

def get_external_borrower_config():
    return input("Is the external borrower new or existing? \n1. New Borrower \n2. Existing Borrower \n3. Close \n").strip()

def get_new_external_borrower_name():
    return input("Enter borrower name: ").strip().capitalize()

def validate_new_external_borrower_name():
    name = get_new_external_borrower_name()

    if not name:
        raise ValueError("External borrower name cannot be empty, please try again!")

    return name

def insert_new_borrower_into_borrowers_table_and_return_db_id(conn, name):
    borrower_id = generate_id(conn, "borrowers", "borrower_id", "B")

    cursor = conn.execute("""
            INSERT INTO borrowers(name, borrower_id)
            VALUES(?, ?)
            """, (name, borrower_id))
    
    return cursor.lastrowid

def retry_until_valid(validation_function, *args):
    while True:
        try:
            result = validation_function(*args)
            break

        except ValueError as e:
            print(e) 

    return result

def existing_borrower_path(conn, borrower_choice):
    config = borrower_configs[borrower_choice]

    display_borrowers(conn, config)

    borrower = retry_until_valid(get_valid_borrower_record, conn, config)
    
    borrower_db_id = borrower["db_id"]

    borrower_type = config["borrower_type"]

    amount = retry_until_valid(get_valid_loan_amount, borrower["name"])

    return LoanDraft(borrower_type, borrower["name"], amount, borrower_db_id)

def external_borrower_path(conn, borrower_choice):
    config = borrower_configs[borrower_choice]

    while True:
        try:
            external_choice = validate_menu_selection(get_external_borrower_config, EXTERNAL_MENU_OPTIONS)

        except ValueError as e:
            print(e)
            continue

        if external_choice == 3:
            return None

        elif external_choice == 1:
            first_time_external_borrower_name = retry_until_valid(validate_new_external_borrower_name)

            amount = retry_until_valid(get_valid_loan_amount, first_time_external_borrower_name)

            return LoanDraft(config["borrower_type"], first_time_external_borrower_name, amount)

        else:
           return existing_borrower_path(conn, borrower_choice)

def change_borrower(conn, loan_draft, borrower_choice):
    config = borrower_configs[borrower_choice]

    if loan_draft.borrower_type == "external" and loan_draft.borrower_db_id is None:
        loan_draft.name = retry_until_valid(validate_new_external_borrower_name)

    else:
        display_borrowers(conn, config)
        borrower = retry_until_valid(get_valid_borrower_record, conn, config)

        loan_draft.name = borrower["name"]
        loan_draft.borrower_db_id = borrower["db_id"]

def change_amount(loan_draft):
    loan_draft.amount = retry_until_valid(get_valid_loan_amount, loan_draft.name)

def review_loan_draft(conn, loan_draft, borrower_choice):
    while True:
        review_choice = retry_until_valid(validate_menu_selection, lambda: get_loan_confirmation_input(loan_draft), LOAN_REVIEW_OPTIONS)

        if review_choice == 1:
            return loan_draft

        elif review_choice == 2:
            change_borrower(conn, loan_draft, borrower_choice)
            print("Borrower name updated successfully!")

        elif review_choice == 3:
            change_amount(loan_draft)
            print("Loan amount updated successfully!")

        elif review_choice == 4:
            print("Loan creation cancelled.")
            return None

def get_or_create_borrower_db_id(conn, confirmed_loan):
    if confirmed_loan.borrower_type == "external" and confirmed_loan.borrower_db_id is None:
        return insert_new_borrower_into_borrowers_table_and_return_db_id(conn, confirmed_loan.name)

    return confirmed_loan.borrower_db_id

def confirmed_loan_summary(loan_id, confirmed_loan):
    print_separator(30)
    print("\tLOAN SUMMARY")
    print_separator(30)
    print(f"\nLOAN ID:\t{loan_id} \nBORROWER TYPE:\t{confirmed_loan.borrower_type} \nBORROWER:\t{confirmed_loan.name} \nAMOUNT:\t\tR{confirmed_loan.amount:.2f} \nDATE ISSUED:\t{confirmed_loan.date_issued:%d %b %Y}\n")
    print_separator(30)
    print("\nLoan created successfully!\n")

def add_loan(conn):
    while True:
        try:
            borrower_choice = validate_menu_selection(get_borrower_menu_input, BORROWER_MENU_OPTIONS)

            if borrower_choice == 3:
                break

            if borrower_choice == 2:
                loan_draft = external_borrower_path(conn, borrower_choice)

                if loan_draft is None:
                    return

            else:
                loan_draft = existing_borrower_path(conn, borrower_choice)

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
                confirmed_loan_summary(loan_id, confirmed_loan)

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
       date = row["Date"]
       status = row["Status"]
       print(f"{loan_id:<9}{name:<15}{borrower_type:<12}R{amount:<15,.2f}{date:<15}{status:<6}")

def update_loan_status(conn):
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

def display_loans_and_calc_balance(table_name):
    
    print(f"{'Loan Id':<10}{'Original':<17}{'Repaid':<19}{'Outstanding':<17}{'Date':<17}")
    print_separator(75)
    
    outstanding_balance = 0

    for loan in table_name:
        loan_id = loan["loan_id"]
        original_loan_amount = loan["original"]
        repaid_amount = loan["repaid"]
        outstanding_amount = loan["outstanding"]
        outstanding_balance += outstanding_amount
        date_issued = loan["date"]
    
        print(f"{loan_id:<10}R{original_loan_amount:<17,.2F}R{repaid_amount:<17,.2F}R{outstanding_amount:<17,.2F}{date_issued:<17}")

    return outstanding_balance

def validate_repayment(borrower_name, outstanding_balance):
    while True:
        try:
            repayment_amount = float(input(f"Enter amount {borrower_name} is repaying: ").strip())
    
            if repayment_amount <= 0:
                print("Repayment amount cannot be below R0!, please try again!")
                continue
    
            elif repayment_amount > outstanding_balance:
                print(f"Repayment amount cannot be higher than R{outstanding_balance:,.2f}, please try again!")
                continue

            else:
                break
            
        except ValueError:
            print("Invalid amount entered, please try again!")
            continue

    return repayment_amount

def allocate_repayment(amount, loans):
    remaining_payment = amount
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

def create_repayment(conn, amount, allocations):
    try: 
        if not allocations:
            raise ValueError("Allocations list cannot be empty!")

        repayment_id = generate_id(conn, "repayments", "repayment_id", "R")
        date_paid = datetime.now().strftime("%Y-%m-%d")

        query = """INSERT INTO repayments(amount, repayment_id, date) VALUES(?, ?, ?)"""
        
        cursor = conn.execute(query, (amount, repayment_id, date_paid))
            
        repayment_db_id = cursor.lastrowid
        
        for allocation in allocations:
            allocation_loan_id, allocation_repaid_amount = allocation

            query = """SELECT id as "db_id" FROM loans WHERE loan_id = ? """
            cursor = conn.execute(query, (allocation_loan_id,))
        
            loan = cursor.fetchone()
            loan_db_id = loan["db_id"]

            query = """ INSERT INTO repayment_allocations(repayment_id, loan_id, amount) VALUES(?, ?, ?) """
            conn.execute(query, (repayment_db_id, loan_db_id, allocation_repaid_amount))
        
        update_loan_status(conn)
        
        conn.commit()
        return repayment_db_id

    except sqlite3.Error:
        conn.rollback() 
        raise

def process_repayment(conn, loans):
    outstanding_balance = display_loans_and_calc_balance(loans)
    
    loan_borrower = loans[0]["name"]
    
    repayment_amount = validate_repayment(loan_borrower, outstanding_balance)
    
    allocations = allocate_repayment(repayment_amount, loans)
    
    create_repayment(conn, repayment_amount, allocations)
    
    print("Repayment successfully logged!")

def get_borrowers_with_outstanding_loans(conn, table_name, singular_name):

    query = f"""SELECT {table_name}.id as 'db_id', {table_name}.{singular_name}_id as '{singular_name}_id', {table_name}.name as 'name'
                        FROM {table_name}
                        WHERE EXISTS (
                            SELECT 1
                            FROM loans
                            LEFT JOIN repayment_allocations
                                on loans.id = repayment_allocations.loan_id
                            WHERE loans.{singular_name}_id = {table_name}.id
                            GROUP BY loans.id, loans.amount
                            HAVING loans.amount - COALESCE(SUM(repayment_allocations.amount), 0) > 0
                            )"""

    outstanding_loans = conn.execute(query).fetchall()

    return outstanding_loans

def get_outstanding_loans_for_borrower(conn, table_name, singular_name, borrower_id):
    query = f"""SELECT loans.loan_id AS 'loan_id', loans.amount AS 'original', COALESCE((SUM(repayment_allocations.amount)), 0) AS 'repaid', loans.amount - COALESCE(SUM(repayment_allocations.amount), 0) AS 'outstanding', loans.date_issued as 'date', {table_name}.id as 'db_id', {table_name}.name as 'name'
                FROM loans
                JOIN {table_name}    
                    ON loans.{singular_name}_id = {table_name}.id
                LEFT JOIN repayment_allocations
                    ON loans.id = repayment_allocations.loan_id	
                WHERE {table_name}.{singular_name}_id = ?
                GROUP BY loans.id, loans.loan_id, loans.amount, loans.date_issued
                HAVING loans.amount - COALESCE(SUM(repayment_allocations.amount), 0) > 0
                ORDER BY loans.date_issued ASC, loans.id ASC"""

    borrower_outstanding_loans = conn.execute(query, (borrower_id,)).fetchall()

    return borrower_outstanding_loans

def build_borrower_configs():
    BORROWER_CONFIGS = {
        1:{
            "table_name" : "members",
            "borrower_type" : "member"
        },

        2:{
            "table_name" : "borrowers",
            "borrower_type" : "external"
        }
    }

    for borrower_config in BORROWER_CONFIGS.values():
        table_name = borrower_config["table_name"]

        borrower_config["singular_name"] = table_name[:-1]
        borrower_config["display_label"] = table_name.upper()

    return BORROWER_CONFIGS

borrower_configs = build_borrower_configs()

def prompt_repayment_choice():
    repayment_choice = int(input("Select borrower type: \n1. Member Repayment \n2. External Borrower Repayment \n3. Close\n").strip())

    return repayment_choice

def validate_repayment_choice():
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

def prompt_borrower_id(borrower_config):
    borrower_id = input(f"Enter {borrower_config['singular_name'].capitalize()} ID or Enter '0' to go back: ").strip().capitalize()

    return borrower_id  

def display_borrowers_with_outstanding_loans(borrowers_with_outstanding_loans, borrower_config):
    print(f"AVAILABLE {borrower_config['display_label']}: \n{borrower_config['singular_name'].capitalize() + ' ID' :<12}{'Name':<17}")

    print_separator(45)

    for row in borrowers_with_outstanding_loans:
        borrower_id = row[f"{borrower_config['singular_name']}_id"]
        name = row["name"]
        print(f"{borrower_id:<12}{name:<17}")

def validate_borrowers_with_outstanding_loans(conn, borrower_config):
    borrowers_with_outstanding_loans = get_borrowers_with_outstanding_loans(conn, borrower_config['table_name'], borrower_config['singular_name'])
    
    if not borrowers_with_outstanding_loans:
        raise ValueError(f"There are no {borrower_config['table_name']} with outstanding loans.")

    return borrowers_with_outstanding_loans

def validate_borrower_id(borrower_config):
    while True:
        borrower_id = prompt_borrower_id(borrower_config)  

        if not borrower_id:
            print(f"{borrower_config['singular_name'].capitalize()} ID cannot be blank, please try again!")
            continue

        break

    return borrower_id

def validate_outstanding_loans_for_borrower(conn, borrower_config, borrower_id):
    borrower_outstanding_loans = get_outstanding_loans_for_borrower(conn, borrower_config['table_name'], borrower_config['singular_name'], borrower_id)

    if not borrower_outstanding_loans:
        raise ValueError(f"{borrower_config['singular_name'].capitalize()} ID '{borrower_id}' has no outstanding loans, please try again!")
    
    return borrower_outstanding_loans
    
def record_repayment(conn, borrower_config):
    while True:
        try:
            borrowers_with_outstanding_loans = validate_borrowers_with_outstanding_loans(conn, borrower_config)
            
        except ValueError as e:
            print(e)
            break
        
        display_borrowers_with_outstanding_loans(borrowers_with_outstanding_loans, borrower_config)

        borrower_id = validate_borrower_id(borrower_config)

        if borrower_id == '0':
            break

        try:
            borrower_outstanding_loans = validate_outstanding_loans_for_borrower(conn, borrower_config, borrower_id)
        
        except ValueError as e:
            print(e)
            continue
        
        process_repayment(conn, borrower_outstanding_loans)
        break

def add_repayment(conn):
    while True:
        
        repayment_choice = validate_repayment_choice()

        if repayment_choice == 3:
            break

        try:
            record_repayment(conn, borrower_configs[repayment_choice])

        except sqlite3.Error as e:
            print(f"Database error: {e}")

def view_repayments(conn):
    cursor = conn.execute("""
                    SELECT repayment_id as "repayment_id", amount as "amount", date as "date"
                    FROM repayments
                """)
    repayments = cursor.fetchall()
    print(f"{'Repayment ID':<15}{'Date':<17}{'Amount'}")
    for payment in repayments:
        repayment_id = payment["repayment_id"]
        amount = payment["amount"]
        date = payment["date"]
        print(f"{repayment_id:<15}{date:<17}R{amount:<17,.2f}")

    while True:
        try:
            menu_choice = int(input("\nWould you like to see allocations for a particular repayment? \n1. Yes \n2. No \n").strip())

            if menu_choice == 1:
                while True:
                    selected_id = input("Enter the Repayment ID: ").strip().capitalize()

                    cursor = conn.execute("""
                            SELECT loans.loan_id as "loan_id", repayment_allocations.amount as "amount", repayments.repayment_id as "repayment_id", repayments.amount as "repayment_amount", repayments.date as "date"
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

                        print(f"Repayment: R{repayment_amount:<,.2f} \nDate: {date_paid} \n")

                        print(f"{'Loan ID':<10}{'Amount'}")
                        for allocation in allocations:
                            loan_id = allocation["loan_id"]
                            amount = allocation["amount"]
                            print(f"{loan_id:<10}R{amount:<17,.2f}")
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

def settlements(conn):
    cursor = conn.execute("""
                SELECT 
                    members.member_id as "member_id", 
                    members.name as "name", 
                    (
                        SELECT COALESCE(SUM(amount), 0)
                        FROM contributions
                        WHERE members.id = contributions.member_id
                    ) AS total_contributions,
                    (
                        SELECT COALESCE(SUM(amount), 0)
                        FROM loans
                        WHERE members.id = loans.member_id
                    ) as total_loans,
                    (
                        SELECT COALESCE(SUM(repayment_allocations.amount), 0)
                        FROM repayment_allocations
                        JOIN loans
                            ON loans.id = repayment_allocations.loan_id
                        WHERE members.id = loans.member_id
                    ) as total_repayments
                FROM members
        """)
    
    settlements = cursor.fetchall()

    print(f"{'Member ID':<15}{'Name':<17}{'Contributions':<15}{'Loans':<17}{'Repayments':<16}{'Outstanding Loan':<19}{'Settlement':<16}{'Remaining Debt':<}")
    print_separator(130)
    for settlement in settlements:
        member_id = settlement["member_id"]
        member_name = settlement["name"]
        total_contributed = settlement["total_contributions"]
        total_loaned = settlement["total_loans"]
        total_repayed = settlement["total_repayments"]
        outstanding_loan = total_loaned - total_repayed
        settlement_amount = max(0, total_contributed - outstanding_loan)
        remaining_debt = max(0, outstanding_loan - total_contributed)
        print(f"{member_id:<15}{member_name:<17}R{total_contributed:<15,.2f}R{total_loaned:<15,.2f}R{total_repayed:<15,.2f}R{outstanding_loan:<18,.2f}R{settlement_amount:<15,.2f}R{remaining_debt:<18,.2f}")

if __name__ == "__main__":   
    #create sqlite members table
    try:
        with sqlite3.connect("shared_pockets.db") as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")

            create_tables(conn)

            while True:
                #Prompt user to select option from the menu
                try:
                    menu_choice = int(input(f"\nSelect an option: \n1. Add member \n2. View members \n3. Record contribution \n4. View contributions \n5. Calculate member total \n6. Calculate group total \n7. Add loan \n8. View loans \n9. Add Repayment \n10. View repayments \n11. View Settlements \n12. Close \n").strip())

                    if menu_choice == 1:
                        add_member(conn)

                    elif menu_choice == 2:
                        if has_members(conn):
                            print("Members")
                            print_separator(35)
                            view_members(conn)
                            
                        else:
                            print("No member has been added yet.")

                    elif menu_choice == 3:
                        if has_members(conn):
                            print("Available members:")
                            print_separator(35)
                            view_members(conn)
                            add_contribution(conn) 
                        else:
                            print("No member has been added yet.")

                    elif menu_choice == 4:
                        if has_members(conn):
                            view_contributions(conn)
                        else:
                            print("No member has been added yet.")

                    elif menu_choice == 5:
                        if has_members(conn):
                            print("Available members:")
                            print_separator(35)
                            view_members(conn)
                            calc_member_total(conn)
                        else:
                            print("No member has been added yet.")

                    elif menu_choice == 6:
                        calc_group_total(conn)

                    elif menu_choice == 7:
                        #if has_members(conn):
                            add_loan(conn)
                        #else:
                        #  print("No contributions have been made yet!")
                    
                    elif menu_choice == 8:
                        view_loans(conn)

                    elif  menu_choice == 9:
                        add_repayment(conn)

                    elif  menu_choice == 10:
                        view_repayments(conn)

                    elif  menu_choice == 11:
                        settlements(conn)

                    elif menu_choice == 12:
                        print("Goodbye!")
                        break

                    else:
                        print("Invalid selection! Please try again.")
                        
                except ValueError:
                        print("Invalid selection! Please try again.")

    except sqlite3.IntegrityError as e:
        if "UNIQUE constraint failed" in str(e):
            print("Member ID already exists. Please use a different member ID.")

        elif "FOREIGN KEY constraint failed" in str(e):
            print("That member does not exist.")

        else:
            print(f"Database Error: {e}")