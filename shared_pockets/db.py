import sqlite3

from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
DATABASE_PATH = PROJECT_ROOT/'shared_pockets.db'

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
                    amount_cents INTEGER NOT NULL,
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
                    amount_cents INTEGER NOT NULL,   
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
                    amount_cents INTEGER NOT NULL,
                    date DATE NOT NULL
            );
        """)
    
    conn.execute("""
                    CREATE TABLE IF NOT EXISTS repayment_allocations (
                    id INTEGER PRIMARY KEY,
                    repayment_id INTEGER,
                    loan_id INTEGER,
                    amount_cents INTEGER NOT NULL,
                    FOREIGN KEY (repayment_id) REFERENCES repayments(id),
                    FOREIGN KEY (loan_id) REFERENCES loans(id)
            );
                """)

def connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn

def generate_id(conn, table_name, column_name, prefix):
    query = f"""SELECT MAX(CAST(SUBSTR({column_name}, 2) AS INTEGER)) FROM {table_name}"""

    cursor = conn.execute(query)
    
    result = cursor.fetchone()
    
    if result[0] is None:
        max_number = 0
    else:
        max_number = result[0]
    
    return prefix + f"{max_number + 1:03}"
    