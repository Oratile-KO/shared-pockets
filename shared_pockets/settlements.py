from shared_pockets.ui import print_separator
from shared_pockets.money import format_amount

def display_settlements(conn):
    cursor = conn.execute("""
                SELECT 
                    members.member_id as "member_id", 
                    members.name as "name", 
                    (
                        SELECT COALESCE(SUM(amount_cents), 0)
                        FROM contributions
                        WHERE members.id = contributions.member_id
                    ) AS total_contributions,
                    (
                        SELECT COALESCE(SUM(amount_cents), 0)
                        FROM loans
                        WHERE members.id = loans.member_id
                    ) as total_loans,
                    (
                        SELECT COALESCE(SUM(repayment_allocations.amount_cents), 0)
                        FROM repayment_allocations
                        JOIN loans
                            ON loans.id = repayment_allocations.loan_id
                        WHERE members.id = loans.member_id
                    ) as total_repayments
                FROM members
        """)
    
    rows = cursor.fetchall()

    print(f"{'Member ID':<15}{'Name':<17}{'Contributions':<15}{'Loans':<17}{'Repayments':<16}{'Outstanding Loan':<19}{'Settlement':<16}{'Remaining Debt':<}")
    print_separator(130)
    for settlement in rows:
        member_id = settlement["member_id"]
        member_name = settlement["name"]
        total_contributed = settlement["total_contributions"]
        total_loaned = settlement["total_loans"]
        total_repayed = settlement["total_repayments"]
        outstanding_loan = total_loaned - total_repayed
        settlement_amount = max(0, total_contributed - outstanding_loan)
        remaining_debt = max(0, outstanding_loan - total_contributed)
        print(f"{member_id:<15}{member_name:<17}{format_amount(total_contributed):<15}{format_amount(total_loaned):<15}{format_amount(total_repayed):<15}{format_amount(outstanding_loan):<18}{format_amount(settlement_amount):<15}{format_amount(remaining_debt):<18}")