import pytest
from shared_pockets.db import (
    create_tables,
    connect,
)

@pytest.fixture
def db():
    """Provide a fresh in-memory database for each test."""
    conn = connect(":memory:")

    create_tables(conn)

    try:
        yield conn
    finally:
        conn.close()

@pytest.fixture
def member(db):
    """Create and return a member's database ID."""
    cursor = db.execute(
        """
        INSERT INTO members (member_id, name, date_joined)
        VALUES (?, ?, ?)
        """,
        ("M001", "Alice", "2026-01-01"),
    )
    db.commit()

    return cursor.lastrowid