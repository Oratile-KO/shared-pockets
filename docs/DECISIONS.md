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

**Update, 03 December 2026:** The dataclass is named `LoanDraft` (no longer `DraftLoan`), and the draft-creation functions are `draft_loan_for_existing_borrower` and `draft_loan_for_external_borrower`. Change amount and change borrower are now implemented in `review_loan_draft`. The borrower and loan inserts already happen in one transaction in `add_loan` (one commit, one rollback), which `test_new_external_borrower_is_rolled_back_if_loan_creation_fails` proves. Extracting them into a single function is a structural cleanup, not a behaviour change.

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
`generate_id` takes the highest existing number and adds one. Numbers above 999 still work (M1000), because the width is only a minimum. The real risks are text sorting (M1000 sorts before M999 as text), two simultaneous users generating the same ID, and ID reuse if the newest row is ever deleted.

**Update: 05 December 2026:** The earlier claim that this "breaks past 999" was wrong. Whether to store the prefixed ID at all, or display a letter plus the zero-padded integer `id`, is now an open design question that changes the schema, so it must be decided before the schema freeze.

---

## Module layering for borrowers

**Date:** 03 December 2026

**Status:** Accepted, applies when `borrowers.py` is created

### Context
`repayments.py` imports from `loans.py`; adding `borrowers.py` could create a circular import.

### Decision
`borrowers.py` sits at the same layer as `members.py` and imports only `db`, `config` and `ui`. It must never import from `loans` or `repayments`.

---

## Amounts have at most two decimal places and a strict input format

**Date:** 03 December 2026

**Status:** Implemented in `money.py`

### Context
Amounts are rand values, and the smallest real unit is one cent. The validators currently use Python's `float()`, which accepts many forms that are not what a person types for a rand amount: `nan`, `inf`, scientific notation (`1e3`), underscores (`1_000`), a leading plus, and values below a cent (`0.001`). The loan, contribution and repayment code each have their own copy of this check, and the repayment prompt parses the input inline.

Thousands separators and decimal commas are ambiguous. "1,000" could mean one thousand (English-style grouping) or one rand (the South African decimal-comma convention), so accepting either meaning risks silently recording an amount that is wrong by a factor of a thousand.

### Decision
Every amount (contributions, loans, repayments, and later fees) must be greater than zero, with at most two decimal places. The check is applied to the text entered, before conversion to a number.

Accepted format: an optional leading "R" (any case, optionally followed by a space), then one or more digits, optionally followed by a decimal point and one or two digits. Examples: 10, 10.5, 10.50, 0.50, R10.

Rejected:
* blank input
* scientific notation, `nan` and `inf`
* underscores
* a leading plus or minus sign
* a decimal point with no digit before or after it (`.5`, `5.`)
* thousands separators (comma or space)
* a comma as the decimal separator

Rejecting thousands separators and decimal commas is deliberate: a silently wrong amount is worse than an error message. Error messages state the expected format, for example "Enter the amount as digits with up to two decimals, for example 1500 or 1500.50."

### Consequences
* The three validator copies, plus the inline repayment check, become one shared function in M1.
* Strict `xfail` tests document the current gaps until M1 is done.
* Displayed amounts use grouping commas (for example R1,500.00) but typed amounts cannot, so a person copying a displayed amount back in will see an error. Accepting strictly formatted grouping commas (groups of exactly three digits) may be reconsidered in M1, because that form is unambiguous.
* The text-based check feeds the Phase 1 decision between integer cents and `Decimal`, since parsing the string is where the two-decimal rule is enforced.

**Update, 17 December 2026:**
* Grouping commas are decided: input rejects them, while `format_amount` displays them from R1,000 (for example R1,500.00). The earlier consequence that grouping commas "may be reconsidered in M1" no longer applies. The mismatch is documented by tests (`test_format_amount_output_with_commas_is_not_parseable`); if grouping commas are ever accepted, those tests and the round-trip tests are the ones to change.
* Leading zeros are accepted ("007" is R7.00) and count towards the seven-digit limit ("00000001" is rejected).
* `parse_amount` does not strip whitespace. Prompts strip before calling it, and unstripped input is rejected rather than silently accepted.
* The format error message must state that commas and spaces inside the number are not accepted, with an example, for instance: "Please enter an amount using digits and up to two decimals, with no commas or spaces inside the number, e.g. 1500 or R1500.50."

**Update, 19 December 2026:** Enforcement is implemented in `parse_amount` in `money.py`, which is now the only place amounts are validated. The consequence that strict `xfail` tests document the current gaps no longer applies. The format error message now states that commas and spaces inside the number are not accepted.

---

## Seed script for the development database

**Date:** 06 December 2026

**Status:** Implemented

### Context
Rebuilding the test database by hand is slow, and schema changes in Phase 1
will force frequent rebuilds. The data should also exercise the rules in the
README (FIFO across loans, same-date tie-break, settlement shortfall).

### Decision
`python -m shared_pockets.seed` builds a deterministic database of fictional
people and fixed amounts. It reuses the app's own functions, so a schema or
rule change that breaks the app also breaks the seed. It builds into a
temporary file and swaps it into place, so a failed build never leaves a
half-seeded database. An existing database is only replaced with `--reset`,
after the script shows what the file contains and asks for confirmation
(`--yes` skips the prompt for tests).

### Consequences
* The default target is the app's own database, because the app cannot open
  another file yet. At the schema freeze, either default the seed to a separate
  development database (and make the app's path configurable) or remove
  `--reset`, so the script cannot touch real records.
* `create_repayment` gained an optional `date_paid`.
* `test_display_settlements_matches_the_documented_figures` is a
  characterisation test of the printed output; update or delete it when
  `display_settlements` is split.

---

## Minimum supported Python version is 3.13

**Date:** 08 December 2026

**Status:** Accepted

### Context
`pyproject.toml` declared `>=3.10`, but Python 3.10 has reached end of life and 3.11 receives security fixes only until October 2027. The project is developed on Python 3.14. Nothing tested the declared minimum, so the claim could not be trusted.

### Decision
The minimum supported version is 3.13 (security fixes until October 2029). Continuous integration runs the test suite on 3.13 and 3.14, on both Linux and Windows. The minimum is the same in `pyproject.toml`, the README and the CI matrix.

### Consequences
* CI is what keeps the claim honest: if the code starts using a feature newer than 3.13, the 3.13 jobs fail.
* Testing only two versions keeps maintenance low. 3.15 can be added to the matrix once it is wanted.
* The minimum changes only by a deliberate decision, recorded here, and should be revisited before 3.13 reaches end of life.

---

## Continuous integration

**Date:** 08 December 2026

**Status:** Implemented

### Context
Phase 1 changes the schema, money handling and dates, which are riskier than the refactors so far. Without automatic checks, a break could go unnoticed, and the declared minimum Python version was untested.

### Decision
A GitHub Actions workflow runs `pytest` on every push to `main` and every pull request into `main`. It runs on Linux and Windows (the seed script replaces files, which behaves differently on Windows), on Python 3.13 and 3.14. Branch protection requires all four jobs to pass before merging.

### Consequences
* A red check blocks a merge, including when a strict `xfail` test starts passing and its marker has not been removed.
* Renaming the job or changing the matrix requires updating the required checks in the branch protection rule.
* Feature-branch pushes get no run until a pull request is opened.

---

## Money is stored and calculated as integer cents

**Date:** 09 December 2026

**Status:** Implemented

### Context
Amounts are currently stored as floats (SQLite REAL). Most money arithmetic happens in SQL (`close_fully_repaid_loans`, `fetch_outstanding_loans`, `display_settlements`), and SQLite has no true decimal type: a DECIMAL column gets NUMERIC affinity, and values are processed as binary floating point. Storing decimal values as text does not help, because SQLite converts text to floating point when summing it.

Experiment (in-memory SQLite database):
* `SUM` over the values `0.1` and `0.2` gives `0.30000000000000004`.
* `0.30 - SUM(0.1, 0.2) = 0` is false, which is why a loan repaid in two parts can stay open (the strict `xfail` test).
* `SUM` over the integers `10` and `20` gives `30`, and `30 - SUM(10, 20) = 0` is true.

### Decision
All money is stored and calculated as integer cents.
* Columns are named `amount_cents` (and `_cents` for any other money column), and Python names follow the same rule, so rands and cents cannot be mixed by accident.
* Amounts are typed and displayed in rands. All conversion happens in one small module with `parse_amount` (text to cents) and `format_amount` (cents to text). Nothing else multiplies or divides by 100.
* `parse_amount` works on the validated text (the amount format decision) without converting to float: the whole part and the fraction part are separated and combined as integers, with the fraction padded to two digits. `format_amount` uses integer division with remainder and zero-pads the cents.
* Division (proportional distribution) uses integer arithmetic with a deterministic remainder rule, so the shares always add up to exactly the distributed total. The specific rule is decided in the M4 rounding issue.

Worked examples (each becomes a test):
* `"10"` is 1000, `"10.5"` is 1050, `"10.05"` is 1005, `"0.29"` is 29, `"R10.50"` is 1050.
* 1000 cents displays as `R10.00`, and 150000 cents as `R1,500.00`.
* A R0.30 loan repaid as R0.10 then R0.20: 30 − (10 + 20) = 0, so the loan closes.
* R100.00 shared equally by three members: 3333, 3333 and 3334 cents, which add up to exactly 10000.

### Consequences
* Existing SQL keeps its shape and becomes exact, so no money maths has to move into Python.
* The test database is recreated from the seed (the schema changes before the freeze). The seed's documented figures (R2,250 pool, R3,750 entitlements) must come out identical, which is the check that nothing broke.
* The shared validator returns cents, and `allocate_repayment` and loan closing compare integers.
* Display code in every module changes to use `format_amount`.
* Money-related `xfail` markers are removed as the tests flip to passing.

**Update, 17 December 2026:**
* Implemented in `shared_pockets/money.py`. `parse_amount` converts through `Decimal` built from text that has already passed the format check, so no float is involved. The result is exact because at most seven whole digits and two decimals is far inside `Decimal`'s default 28-digit precision.
* Negative cent values format with the sign before the currency symbol (`-R10.50`), because reconciliation differences in M3 can be negative.
* `format_amount` output includes grouping commas from R1,000, so it is not parseable by `parse_amount` (see the amount format entry).
* Passing the wrong type (a non-string to `parse_amount`, a non-integer or a `bool` to `format_amount`) is a programming error, not bad user input, so it raises `TypeError` and fails loudly. `ValueError` is reserved for bad user input, in line with the ValueError policy.

**Update, 19 December 2026:**
* Implemented. The four money columns (`contributions`, `loans`, `repayments`, `repayment_allocations`) are `amount_cents INTEGER`, and every query, insert and display call uses them.
* Variables holding cents carry a `_cents` suffix, and variables holding typed text are named `amount_text`. The row keys `original`, `repaid` and `outstanding` returned by `fetch_outstanding_loans` also hold cents; their names are unchanged.
* Wrong-type arguments to `parse_amount` and `format_amount` raise `TypeError`, as stated above. `ValueError` is only raised for bad user input.
* The checks that nothing changed are the money tests and the seed figures (R2,250 available pool, R3,750 member entitlements).

---

## Maximum amount for a single entry is R1,000,000

**Date:** 17 December 2026

**Status:** Implemented

### Context
The amount format decision (03 December 2026) fixed what a valid amount looks like, but not how large it may be. Without a limit, a typing slip such as an extra zero is accepted silently, and very large values cause technical problems: `Decimal` arithmetic rounds to 28 significant digits by default, and SQLite integers are 64-bit, so a value that is too large raises an error on insert. The stokvel's members do not make transactions anywhere near this size.

### Decision
A single typed amount (contribution, loan, repayment, and later fees) may not exceed R1,000,000 (`MAX_AMOUNT = 1_000_000` in `money.py`).
* The limit applies to one typed amount, not to totals. Pools, balances and sums are not capped.
* The amount pattern also allows at most seven whole digits, as a first coarse check. The constant is the real limit, and the two must be changed together if the limit is ever raised.
* An amount above the limit is rejected with a message that states the limit.
* An amount exactly at the limit is accepted, and one cent above it is rejected. Both are tested.

### Consequences
* R1,000,000 is 100,000,000 cents, far inside SQLite's 64-bit integer range, so stored amounts and their sums cannot overflow in practice.
* `Decimal` multiplication stays exact for every accepted amount.
* A genuine amount above the limit cannot be entered. If the group's activity ever grows to that scale, raising the limit is a deliberate change: update the constant and the pattern, update the boundary tests, and add a dated note here.

---

## Over-allocation of a loan is rejected

**Date:** 18 December 2026

**Status:** Accepted, not yet implemented (schema review)

### Context
A repayment allocation may exceed the outstanding balance of the loan it targets. The UI path prevents this: `validate_repayment_amount` rejects an amount above the total outstanding, and `allocate_repayment` caps each allocation at that loan's outstanding. The direct-call path through `create_repayment` does not check, so a caller can write an allocation larger than the loan.

The failure mode is silent. With the current queries, a loan whose allocations exceed its amount has outstanding `< 0`: `close_fully_repaid_loans` compares `= 0` and leaves the loan `open`, while `fetch_outstanding_loans` and `fetch_borrowers_with_outstanding_loans` filter with `HAVING ... > 0` and hide it. The loan is then `status='open'` but invisible to the repayment menus. If the same borrower takes another loan, the negative outstanding offsets the new loan in any balance calculation that does not go through the `HAVING` filter.

The bug predates the float-to-integer refactor (with floats the same `≠ 0` comparison hides the loan), so it is a behaviour change, not a storage change, and is kept out of the money-in-cents branch. `test_repayment_stored_as_integer` had over-allocation baked into its fixture (a 10000-cent loan repaid by a 10050-cent allocation), which is how the gap surfaced.

### Decision
Over-allocation is rejected in `create_repayment` with `ValueError`, alongside the existing empty-allocations check:
* the sum of the allocations must equal `amount_cents`,
* every allocation amount must be greater than zero,
* no allocation may exceed the target loan's current outstanding balance,
* every `loan_id` in the allocations must exist.

A schema-level `TRIGGER` that rejects the same conditions is added in the schema review as defence in depth, since a SQL `CHECK` constraint cannot express "sum of allocations ≤ loan amount". Both are tracked in the schema-review issue.

### Consequences
* `test_repayment_stored_as_integer` must be corrected to use a loan that is not over-allocated (loan `20000` or repayment `10000`) so the test checks storage type, not allocation invariants. This edit is in the money-in-cents branch; the guard itself is not.
* `allocate_repayment` breaks out of its loop with `remaining_payment > 0` if `amount_cents` exceeds the total outstanding, dropping the remainder silently. Worth a one-line `ValueError` once a direct caller exists; the UI path cannot reach it.
* A race between two concurrent `create_repayment` calls both reading a loan as outstanding is not covered by the guard. Not reachable in the current single-process menu loop, but relevant if a web interface is added (the `LoanDraft` decision anticipates one). The SQLite write lock serialises the commits but not the reads.
* A regression test for each rejection case is added with the guard. A `xfail(strict=True)` test documents the current acceptance until the guard lands, per the "Test conventions" decision.
* If a deliberate overpayment is ever accepted (a prepayment credit), `close_fully_repaid_loans` should compare `<= 0` rather than `= 0`. Not decided here; the guard makes the question moot until then.