from shared_pockets.members import fetch_member_db_id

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