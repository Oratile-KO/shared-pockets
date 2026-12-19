import sqlite3, pytest

from shared_pockets.db import create_tables

def test_create_tables(db):
    expected_table_names = {
        'members',
        'contributions',
        'loans',
        'repayments',
        'repayment_allocations',
        'borrowers'
    }

    tables = db.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
            AND name NOT LIKE 'sqlite_%'
        ORDER BY name;
    """).fetchall()

    returned_table_names = {table[0] for table in tables}

    assert returned_table_names == expected_table_names

def test_connect_returns_rows_accessible_by_column_name(db, member):

    row = db.execute(
        "SELECT * FROM members WHERE id = ?", (member,)
    ).fetchone()

    assert row["name"] == 'Alice'
    
def test_connect_enforces_foreign_keys(db):
    member_id = 1

    with pytest.raises(sqlite3.IntegrityError):
            db.execute("""
            INSERT INTO contributions(member_id, amount_cents, date)
            VALUES(?, 300, '2026-01-15')
            """, (member_id,))

def test_create_tables_can_run_twice(db):
    create_tables(db)

    tables_before = {
        row[0]
        for row in db.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()
    }

    create_tables(db)

    tables_after = {
        row[0]
        for row in db.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()
    }

    assert tables_after == tables_before

def test_contribution_rejects_invalid_member(db):

    with pytest.raises(sqlite3.IntegrityError):
        db.execute("""
            INSERT INTO contributions(member_id, amount_cents, date)
            VALUES(1, 300, '2026-01-15')
        """)

def test_contribution_accepts_valid_member(db, member):

    db.execute("""
        INSERT INTO contributions(member_id, amount_cents, date)
        VALUES(?, 300, '2026-01-15')
    """, (member,))

    contribution = db.execute("""
        SELECT *
        FROM contributions
    """).fetchone()

    assert contribution['amount_cents'] == 300
    assert contribution['member_id'] == member

def test_duplicate_member_id_rejected(db):

    db.execute("""
        INSERT INTO members(member_id, name, date_joined)
        VALUES('M001', 'Mosa','2026-01-19')
    """)

    with pytest.raises(sqlite3.IntegrityError):
        db.execute("""
            INSERT INTO members(member_id, name, date_joined)
            VALUES('M001', 'Lemo','2026-02-20')
        """)

def test_member_loan_rejects_external_borrower_id(db):
        
    cursor = db.execute("""
        INSERT INTO borrowers(borrower_id, name)
        VALUES('B001', 'Sli')
    """)

    borrower_db_id = cursor.lastrowid

    with pytest.raises(sqlite3.IntegrityError) as context:
        db.execute("""
            INSERT INTO loans(
                loan_id, borrower_type, borrower_id,
                amount_cents, date_issued, status
            )
            VALUES('L001', 'member', ?, 4500, '2026-06-18', 'open')
        """, (borrower_db_id,))

    assert context.value.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_CHECK

def test_member_loan_accepts_valid_member(db, member):

    db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, member_id,
            amount_cents, date_issued, status
        )
        VALUES('L001', 'member', ?, 2000, '2026-08-18', 'open')
    """, (member,))

    loan = db.execute("""
        SELECT *
        FROM loans
    """).fetchone()

    assert loan['borrower_type'] == 'member'
    assert loan['member_id'] == member
    assert loan['borrower_id'] is None
    assert loan['amount_cents'] == 2000

def test_external_loan_accepts_valid_external_borrower(db):

    cursor = db.execute("""
        INSERT INTO borrowers(borrower_id, name)
        VALUES('B001', 'James')
    """)

    borrower_db_id = cursor.lastrowid

    db.execute("""
        INSERT INTO loans(
            loan_id, borrower_type, borrower_id,
            amount_cents, date_issued, status
        )
        VALUES('L001', 'external', ?, 1500, '2026-04-12', 'open')
    """, (borrower_db_id,))

    loan = db.execute("""
        SELECT *
        FROM loans
    """).fetchone()

    assert loan['borrower_type'] == 'external'
    assert loan['member_id'] is None
    assert loan['borrower_id'] == borrower_db_id
    assert loan['amount_cents'] == 1500