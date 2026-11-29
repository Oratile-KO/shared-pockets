import sqlite3, pytest
from shared_pockets.db import create_tables

@pytest.fixture
def db():
    """Provide a fresh in-memory database for each test."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    create_tables(conn)

    try:
        yield conn
    finally:
        conn.close()
