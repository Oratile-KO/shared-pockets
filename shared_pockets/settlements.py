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

    print(f"{'Member ID':<15}{'Name':<17}{'Contributions':<17}{'Loans':<17}{'Repayments':<17}{'Outstanding Loan':<19}{'Settlement':<17}{'Remaining Debt'}")
    print_separator(133)
    for settlement in rows:
        member_id = settlement["member_id"]
        member_name = settlement["name"]
        contributed_cents = settlement["total_contributions"]
        loaned_cents = settlement["total_loans"]
        repaid_cents = settlement["total_repayments"]
        outstanding_loan_cents = loaned_cents - repaid_cents
        settlement_cents = max(0, contributed_cents - outstanding_loan_cents)
        remaining_debt_cents = max(0, outstanding_loan_cents - contributed_cents)
        print(f"{member_id:<15}{member_name:<17}{format_amount(contributed_cents):<17}{format_amount(loaned_cents):<17}{format_amount(repaid_cents):<17}{format_amount(outstanding_loan_cents):<19}{format_amount(settlement_cents):<17}{format_amount(remaining_debt_cents)}")