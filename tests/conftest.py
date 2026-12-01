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
