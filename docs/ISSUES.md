# Issues

### 1. Improve database integrity error handling in menu operations.

- Handle `sqlite3.IntegrityError` closer to the operation that causes it.
- Allow users to recover from database errors without restarting the application.
- Preserve meaningful error messages.

## Medium Priority

### M1. Floating-point precision in loan repayments

* `close_fully_repaid_loans()` checks whether `amount - repaid == 0`.
* `allocate_repayment()` checks whether `remaining == 0`.
* Floating-point precision can leave tiny residual amounts, preventing a fully repaid loan from closing.
* Action: Write tests covering floating-point rounding errors and consider using Decimal for monetary calculations.

### M3. Potential circular imports between borrowers and loans
* `repayments.py` currently imports from `loans.py.`
* Introducing `borrowers.py` could create circular dependencies between these modules.
* Action: Review module dependencies when creating `borrowers.py` and consider moving shared functionality into a separate module if necessary.

## Backlog

### B1. Name capitalisation

* `.capitalize()` lowercases every character after the first.
* For example, `'m001'` becomes `'M001'`
* This is acceptable for certain identifiers but unsuitable for personal names.
* Action: Reconsider name formatting and avoid blindly applying `.capitalize()` to names. 

### B2. Dynamic SQL identifiers

* Borrower table and column names are constructed using f-strings from `BORROWER_CONFIGS`.
* This is currently safe because the values originate from internal configuration rather than user input.
* Action: Document this design decision in DECISIONS.md and ensure these values remain trusted.
* Also reconsider using `table_name[:-1]` to derive singular table names, as this is fragile. Prefer explicitly defining singular names in the configuration.