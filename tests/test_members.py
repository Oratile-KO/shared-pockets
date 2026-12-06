from shared_pockets.members import (
    fetch_member_db_id,
    insert_member,
)

def test_get_member_db_id_with_valid_member(db, member):
      
    member_id = 'M001'

    returned_member_db_id = fetch_member_db_id(db, member_id)

    assert returned_member_db_id == member

def test_get_member_db_id_with_invalid_member(db):
        
    db.execute("""
        INSERT INTO members(member_id, name, date_joined)
        VALUES('M001', 'Mosa','2026-09-13')
    """)

    db.commit()

    invalid_member_id = 'M999'

    returned_member_db_id = fetch_member_db_id(db, invalid_member_id)

    assert returned_member_db_id is None

def test_insert_member_returns_the_row_id_and_generates_member_ids(db):
    first = insert_member(db, "Alice", "2026-01-05")
    second = insert_member(db, "Bongani", "2026-01-05")

    rows = db.execute(
        "SELECT id, member_id, name, date_joined FROM members ORDER BY id"
    ).fetchall()

    assert [tuple(row) for row in rows] == [
        (first, "M001", "Alice", "2026-01-05"),
        (second, "M002", "Bongani", "2026-01-05"),
    ]