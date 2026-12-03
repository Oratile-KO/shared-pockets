# Decisions

Entries are history. Do not rewrite old entries; add a dated update note instead.

Format: Title, Date, Status, Context, Decision, Consequences.

---

## Introduce LoanDraft dataclass for deferred execution

**Date:** 04 November 2026

**Status:** Implemented (see update note)

### Context
Previously, the add_loan flow immediately executed database operations (inserting a new external borrower and issuing the loan) as soon as the user entered the amount. This created two problems:

* Lack of atomicity: if the database failed after inserting the new borrower but before inserting the loan, it left an orphaned borrower record.
* Poor user experience: the user had no opportunity to review the loan details before the transaction was committed.

### Decision
Introduce a dataclass to store the pending loan details in memory. The loan creation paths stop executing database inserts and return the draft instead. The main flow presents the draft to the user for confirmation or editing before any database writes occur.

### Consequences
* Positive: gathering data is separated from persistence, and the loan can be confirmed before a transaction opens.
* Positive: once confirmed, the draft can be passed to a single service function that does the inserts in one try/except/rollback block.
* Positive: the dataclass is a plain data object that a web interface can reuse.
* Negative: the change-amount and change-borrower options were not implemented at the time.

**Update, 03 December 2026:** The dataclass is named `LoanDraft` (no longer `DraftLoan`), and the draft-creation functions are `draft_loan_for_existing_borrower` and `draft_loan_for_external_borrower`. Change amount and change borrower are now implemented in `review_loan_draft`. The borrower and loan inserts still happen in separate steps inside `add_loan`; a single atomic service function is planned for M3.

---

## Build borrower SQL from configuration values

**Date:** 03 December 2026 (recorded; the pattern predates this entry)

**Status:** Accepted, with follow-up

### Context
Borrower table and column names are constructed with f-strings from `BORROWER_CONFIGS`, and `generate_id` builds SQL from table and column names too. SQL identifiers cannot be passed as query parameters.

### Decision
Accept this while every identifier comes from internal configuration and never from user input.

### Consequences
* Safe today, but fragile: a future caller could pass user input.
* Follow-up: validate identifiers against an allowlist, and define singular names explicitly in the configuration instead of deriving them with `table_name[:-1]`.

---

## Single place for connection setup

**Date:** 03 December 2026

**Status:** Implemented

### Context
Connection setup (row factory, foreign keys) was duplicated in the app and the test fixture, and the connection was never closed.

### Decision
`connect(db_path)` in `db.py` is the only place connections are created. `main()` opens the connection and closes it in a `finally` block. Tests use the same function with `":memory:"`.

### Consequences
Tests exercise the same setup as the app. A schema migration step will slot in between `connect()` and `create_tables()` in Phase 1.

---

## Database location

**Date:** 03 December 2026

**Status:** Implemented

### Context
A relative database path creates a second database when the app is launched from another folder.

### Decision
The path is resolved from the source files to the project root (`DATABASE_PATH`). It is not configurable by environment variable yet.

### Consequences
Works for a project checkout (editable install). A regular install would point inside site-packages, so this must be revisited before deployment.

---

## Test-only database until the first deployable version

**Date:** 03 December 2026

**Status:** Accepted

### Context
The database currently holds made-up data. Schema changes are cheap now and expensive once real family records exist.

### Decision
Make breaking schema changes freely until the first deployable version, then freeze the schema and use versioned migrations (`PRAGMA user_version`).

### Consequences
Phase 1 decisions (money, dates, reversals, fee records) should be made before real data is entered. The real family data must not be entered before the freeze.

---

## Test conventions

**Date:** 03 December 2026

**Status:** Implemented

### Decision
* One `db` fixture in `conftest.py`, backed by an in-memory database; shared fixtures such as `member` live there too.
* Test files mirror modules (`test_<module>.py`).
* Plain test functions and `unittest.mock.patch` for scripted input; `Mock(wraps=db)` for rollback assertions.
* Known bugs are documented with `xfail(strict=True)` and removed when fixed.

---

## ValueError policy

**Date:** 03 December 2026

**Status:** Accepted

### Context
The menu loop no longer wraps every handler in `except ValueError`, so an unexpected `ValueError` from a handler (for example the empty-allocations check in `create_repayment`) ends the program with a traceback.

### Decision
Catch `ValueError` only where it means bad user input. Anything else should fail loudly so bugs are not hidden as "Invalid selection".

### Consequences
Database errors are still handled only at the top level, so one error ends the session. Handling them closer to the operation is tracked as a GitHub issue.

---

## Confirm before save

**Date:** 03 December 2026

**Status:** Implemented for loans

### Decision
Data that will be written is shown to the user for confirmation before any database write, so a transaction opens only after confirmation. This is currently implemented for loans only.

---

## Bank charges are the borrower's responsibility

**Date:** 03 December 2026

**Status:** Accepted, not yet implemented (M3)

### Decision
Bank charges on a loan are the borrower's responsibility. They are recorded as separate fee records linked to the loan, not added into the loan amount.

### Consequences
Requires a fees table (Phase 1) and changes to outstanding-balance calculations (M3).

---

## ID prefix conventions

**Date:** 03 December 2026

**Status:** Implemented

### Decision
Human-readable IDs use a letter prefix and three digits: M (member), B (borrower), L (loan), R (repayment). Each table also has an integer primary key `id` used for foreign keys.

### Consequences
`generate_id` takes the highest existing number and adds one. This breaks past 999 (width) and is not safe for concurrent users, which matters when the web version arrives.

---

## Module layering for borrowers

**Date:** 03 December 2026

**Status:** Accepted, applies when `borrowers.py` is created

### Context
`repayments.py` imports from `loans.py`; adding `borrowers.py` could create a circular import.

### Decision
`borrowers.py` sits at the same layer as `members.py` and imports only `db`, `config` and `ui`. It must never import from `loans` or `repayments`.