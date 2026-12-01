import sqlite3

from shared_pockets.db import (
    create_tables,
    connect,
    DATABASE_PATH,
)
from shared_pockets.ui import (
    print_separator,
    validate_menu_selection,
)

from shared_pockets.members import (
    add_member, 
    view_members,
    has_members,
)

from shared_pockets.contributions import (
    add_contribution,
    view_contributions,
    display_group_total, 
    display_member_total,
)

from shared_pockets.loans import (
    add_loan,
    view_loans,
)

from shared_pockets.repayments import (
    add_repayment,
    view_repayments,
)

from shared_pockets.settlements import display_settlements

MAIN_MENU_OPTIONS = range(1, 13)

def prompt_main_menu_choice():
    return input("\nSelect an option: \n1. Add member \n2. View members \n3. Record contribution \n4. View contributions \n5. Calculate member total \n6. Calculate group total \n7. Add loan \n8. View loans \n9. Add Repayment \n10. View repayments \n11. View Settlements \n12. Close \n").strip()

def main():
    conn = connect(DATABASE_PATH)
    try:
        create_tables(conn)

        while True:
            try:
                menu_choice = validate_menu_selection(prompt_main_menu_choice, MAIN_MENU_OPTIONS)

            except ValueError as e:
                print(e)
                continue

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
                    display_member_total(conn)
                else:
                    print("No member has been added yet.")

            elif menu_choice == 6:
                display_group_total(conn)

            elif menu_choice == 7:
                add_loan(conn)
            
            elif menu_choice == 8:
                view_loans(conn)

            elif  menu_choice == 9:
                add_repayment(conn)

            elif  menu_choice == 10:
                view_repayments(conn)

            elif  menu_choice == 11:
                display_settlements(conn)

            elif menu_choice == 12:
                print("Goodbye!")
                break
    finally:
        conn.close()   

if __name__ == "__main__":   
    try:
        main()

    except sqlite3.IntegrityError as e:
        if "UNIQUE constraint failed" in str(e):
            print("Member ID already exists. Please use a different member ID.")

        elif "FOREIGN KEY constraint failed" in str(e):
            print("That member does not exist.")

        else:
            print(f"Database Error: {e}")