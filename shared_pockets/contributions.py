import sqlite3

from datetime import datetime

from shared_pockets.members import fetch_member_db_id
from shared_pockets.money import (
    format_amount,
    parse_amount,
)

def insert_contribution(conn, member_db_id, contribution_amount, contribution_date):
    try:
        conn.execute("""
            INSERT INTO contributions (member_id, amount_cents, date)
            VALUES (?, ?, ?)
            """, (member_db_id, contribution_amount, contribution_date))

        conn.commit()
    
    except sqlite3.Error:
        conn.rollback()
        raise

def ask_contribution_amount():
    while True:
        amount_cents = input("Enter amount member is contributing: ").strip()

        try:
            contribution_amount = parse_amount(amount_cents)
            break

        except ValueError as e:
            print(str(e))
            continue
        
    return contribution_amount

def add_contribution(conn):
    
    member_db_id = ask_member_db_id(conn)
    
    contribution_amount = ask_contribution_amount()

    contribution_date = datetime.now().strftime("%Y-%m-%d")

    insert_contribution(conn, member_db_id, contribution_amount, contribution_date)

    print("Contribution added successfully!")

def view_contributions(conn):
    cursor = conn.execute("""
            SELECT members.member_id, members.name, contributions.amount_cents, contributions.date
            FROM members
            INNER JOIN contributions
                ON members.id = contributions.member_id;
                    """)
    
    print(f"{'Member ID':<12}{'Name':<15}{'Amount':<13}{'Date Paid':<12}")

    for row in cursor:
        member_id = row[0]
        name = row[1]
        amount_cents = row[2]
        date_paid = row[3]

        print(f"{member_id:<12}{name:<15}{format_amount(amount_cents):<13}{date_paid:<12}")

def display_member_total(conn):
    member_id = input("Enter Member ID: ").strip().capitalize()

    if not member_id:
        print("Member ID cannot be empty! Please try again.")
        return
    
    cursor = conn.execute("""
                SELECT members.member_id, members.name, SUM(contributions.amount_cents) as member_total 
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
        print(f"The total for {result[1]} is {format_amount(result[2])}")

def display_group_total(conn):
    cursor = conn.execute("SELECT SUM(amount_cents) FROM contributions")

    result = cursor.fetchone()

    if result[0] is None:
        print("No contributions have been made yet.")
        return
    
    else:
        print(f"The total group contribution is {format_amount(result[0])}")

def ask_member_db_id(conn):
    while True:
        member_id = input("Enter Member ID of the member contributing: ").strip().capitalize()

        if not member_id:
            print("Member ID cannot be empty! Please try again.")
            continue

        result = fetch_member_db_id(conn, member_id)
    
        if result is None:
            print("Member ID not found! Please try again.")
            continue
    
        member_db_id = result
        break

    return member_db_id