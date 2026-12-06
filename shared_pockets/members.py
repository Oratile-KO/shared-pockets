from datetime import datetime
from shared_pockets.ui import print_separator
from shared_pockets.db import generate_id

def insert_member(conn, name, date_joined):
    member_id = generate_id(conn, "members", "member_id", "M")

    cursor = conn.execute("""
        INSERT INTO members (member_id, name, date_joined)
        VALUES (?, ?, ?)
    """, (member_id, name, date_joined))

    return cursor.lastrowid

def add_member(conn):
    while True:
        name = input("Enter member name: ").strip().capitalize()

        if not name:
            print("Name cannot be empty!")
            continue
        
        else:
            while True:
                date_joined = input("Enter date joined (YYYY-MM-DD): ").strip()
            
                try:
                    datetime.strptime(date_joined, "%Y-%m-%d")
            
                except ValueError:
                    print("Invalid date. Use YYYY-MM-DD.")
                    continue
                break

        insert_member(conn, name, date_joined)

        conn.commit()
        print("Member successfully added!")
        break

def has_members(conn):
    cursor = conn.execute("""
        SELECT EXISTS (
            SELECT 1 FROM members
        )
    """)
    return cursor.fetchone()[0]

def view_members(conn):
    cursor = conn.execute("""SELECT member_id as "member_id", name as "name" FROM members""")

    print(f"{'Member ID':<13}{'Name':<15}")
    print_separator(35)

    for row in cursor:
        member_id = row["member_id"]
        name = row["name"]
        print(f"{member_id:<13}{name:<15}")

def fetch_member_db_id(conn, member_id):

    member_db_id =  conn.execute(
            "SELECT id FROM members WHERE member_id = ?",
            (member_id,)
        ).fetchone()

    if member_db_id is None:
        return None
    
    return member_db_id[0]