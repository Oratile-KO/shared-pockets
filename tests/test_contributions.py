import pytest
import sqlite3

from unittest.mock import patch, call, Mock

from shared_pockets.contributions import (
    add_contribution,
    insert_contribution,
    ask_member_db_id,
    ask_contribution_amount,
    view_contributions,
    display_member_total,
    display_group_total,
)

# --------------------------------------------------
# Add contributions
# --------------------------------------------------
def test_add_contribution_current_behavior(db, member):
    with patch('builtins.input', side_effect=["M001", "200"]):
        add_contribution(db)

    contribution = db.execute("""
        SELECT member_id, amount_cents
        FROM contributions
    """).fetchone()

    contributions_recorded = db.execute("""
        SELECT COUNT(*)
        FROM contributions
    """).fetchone()[0]

    assert contribution['member_id'] == member
    assert contribution['amount_cents'] == 20000
    assert contributions_recorded == 1

def test_add_contribution_accepts_currency_prefix(db, member):
    with patch('builtins.input', side_effect=["M001", "R200.50"]):
        add_contribution(db)

    contribution = db.execute("""
        SELECT member_id, amount_cents
        FROM contributions
    """).fetchone()

    assert contribution['member_id'] == member
    assert contribution['amount_cents'] == 20050

def test_add_contribution_invalid_member_then_valid_member(db, member):
    with patch('builtins.input', side_effect=["M002", "M001", "200"]) as mock_input:
        with patch('builtins.print') as mock_print:
            add_contribution(db)

    contribution = db.execute("""
        SELECT member_id, amount_cents
        FROM contributions
    """).fetchone()

    contributions_recorded = db.execute("""
        SELECT COUNT(*)
        FROM contributions
    """).fetchone()[0]

    assert contribution['member_id'] == member
    assert contribution['amount_cents'] == 20000
    assert contributions_recorded == 1
    assert mock_input.call_count == 3

    assert mock_print.call_args_list == [
        call('Member ID not found! Please try again.'),
        call('Contribution added successfully!')
    ]

def test_add_contribution_member_id_normalization(db, member):
    with patch('builtins.input', side_effect=["  m001  ", "200"]):
        add_contribution(db)

    contribution = db.execute("""
        SELECT member_id, amount_cents
        FROM contributions
    """).fetchone()

    assert contribution['member_id'] == member
    assert contribution['amount_cents'] == 20000

# --------------------------------------------------
# Ask contribution amount
# --------------------------------------------------
def test_ask_contribution_amount_returns_integer_cents():
    with patch('builtins.input', return_value="234.60"):
        amount_cents = ask_contribution_amount()

    assert amount_cents == 23460
    assert isinstance(amount_cents, int)

def test_ask_contribution_amount_accepts_currency_prefix():
    with patch('builtins.input', return_value="R234.60"):
        amount_cents = ask_contribution_amount()

    assert amount_cents == 23460

def test_ask_contribution_amount_reprompts_after_invalid_input():
    with patch('builtins.input', side_effect=["abc", "200"]) as mock_input:
        with patch('builtins.print') as mock_print:
            amount_cents = ask_contribution_amount()

    assert amount_cents == 20000
    assert mock_input.call_count == 2
    assert mock_print.call_count == 1

def test_ask_contribution_amount_reprompts_after_zero():
    with patch('builtins.input', side_effect=["0", "200"]) as mock_input:
        with patch('builtins.print') as mock_print:
            amount_cents = ask_contribution_amount()

    assert amount_cents == 20000
    assert mock_input.call_count == 2
    assert mock_print.call_count == 1

def test_ask_contribution_amount_reprompts_after_excess_decimal_places():
    with patch('builtins.input', side_effect=["10.505", "10.50"]) as mock_input:
        with patch('builtins.print') as mock_print:
            amount_cents = ask_contribution_amount()

    assert amount_cents == 1050
    assert mock_input.call_count == 2
    assert mock_print.call_count == 1

# --------------------------------------------------
# Member ID validation
# --------------------------------------------------
def test_valid_member_db_id(db, member):
    with patch('builtins.input', return_value="M001"):
        member_db_id = ask_member_db_id(db)

    assert member_db_id == member

def test_reprompts_after_empty_member_id(db, member):
    with patch('builtins.input', side_effect=[' ', 'M001']) as mock_input:
        with patch('builtins.print') as mock_print:
            member_db_id = ask_member_db_id(db)

    assert member_db_id == member
    assert mock_input.call_count == 2

    mock_print.assert_called_once_with(
        'Member ID cannot be empty! Please try again.'
    )

def test_reprompts_after_member_id_not_found(db, member):
    with patch('builtins.input', side_effect=['M999', 'M001']) as mock_input:
        with patch('builtins.print') as mock_print:
            member_db_id = ask_member_db_id(db)

    assert member_db_id == member
    assert mock_input.call_count == 2

    mock_print.assert_called_once_with(
        'Member ID not found! Please try again.'
    )

# --------------------------------------------------
# Database insertion
# --------------------------------------------------
def test_valid_insert_contributions(db, member):
    amount_cents = 25000
    date = '2026-09-01'

    insert_contribution(db, member, amount_cents, date)

    contribution = db.execute("""
        SELECT member_id, amount_cents, date
        FROM contributions
    """).fetchone()

    contributions_count = db.execute("""
        SELECT COUNT(*)
        FROM contributions
    """).fetchone()[0]

    assert contribution['member_id'] == member
    assert contribution['amount_cents'] == amount_cents
    assert isinstance(contribution['amount_cents'], int)
    assert contribution['date'] == date

def test_add_contribution_database_error_rollback(db, member):
    db.execute("""
    CREATE TRIGGER fail_contribution_insert
    BEFORE INSERT ON contributions
    BEGIN
        SELECT RAISE(ABORT, 'Simulated contribution failure');
    END;
    """)

    database = Mock(wraps=db)

    with patch('builtins.input', side_effect=["M001", "215"]):
        with pytest.raises(
            sqlite3.IntegrityError,
            match='Simulated contribution failure'
        ):
            add_contribution(database)

    contributions_count = db.execute("""
        SELECT COUNT(*)
        FROM contributions
    """).fetchone()[0]

    members = db.execute("""
        SELECT id, name
        FROM members
    """).fetchall()[0]

    database.rollback.assert_called_once()

    assert contributions_count == 0
    assert members["id"] == member
    assert members["name"] == 'Alice'

def test_insert_contributions_rollback(db, member):
    amount_cents = 25000
    date = '2026-09-01'

    db.execute("""
        CREATE TRIGGER fail_contribution_insert
        BEFORE INSERT ON contributions
        BEGIN
            SELECT RAISE(ABORT, 'Simulated contribution failure');
        END;
    """)

    database = Mock(wraps=db)

    with pytest.raises(
        sqlite3.IntegrityError,
        match='Simulated contribution failure'
    ):
        insert_contribution(database, member, amount_cents, date)

    contributions_count = db.execute("""
        SELECT COUNT(*)
        FROM contributions
    """).fetchone()[0]

    database.rollback.assert_called_once()

    assert contributions_count == 0

# --------------------------------------------------
# Display contributions
# --------------------------------------------------
def test_view_contributions_formats_amounts(db, member, capsys):
    insert_contribution(db, member, 23460, '2026-09-01')

    view_contributions(db)

    output = capsys.readouterr().out

    assert 'M001' in output
    assert 'Alice' in output
    assert 'R234.60' in output
    assert '2026-09-01' in output

def test_display_member_total_formats_amount(db, member, capsys):
    insert_contribution(db, member, 10000, '2026-09-01')
    insert_contribution(db, member, 13460, '2026-09-02')

    with patch('builtins.input', return_value='M001'):
        display_member_total(db)

    output = capsys.readouterr().out

    assert 'The total for Alice is R234.60' in output

def test_display_member_total_without_contributions(db, capsys, member):
    with patch('builtins.input', return_value='M001'):
        display_member_total(db)

    output = capsys.readouterr().out

    assert 'Alice has not made any contributions yet.' in output

def test_display_member_total_unknown_member(db, capsys):
    with patch('builtins.input', return_value='M999'):
        display_member_total(db)

    output = capsys.readouterr().out

    assert "Member 'M999' does not exist!" in output

def test_display_member_total_empty_member_id(db, capsys):
    with patch('builtins.input', return_value=' '):
        display_member_total(db)

    output = capsys.readouterr().out

    assert 'Member ID cannot be empty! Please try again.' in output

def test_display_group_total_formats_amount(db, member, capsys):
    insert_contribution(db, member, 10000, '2026-09-01')
    insert_contribution(db, member, 13460, '2026-09-02')

    display_group_total(db)

    output = capsys.readouterr().out

    assert 'The total group contribution is R234.60' in output

def test_display_group_total_without_contributions(db, capsys):
    display_group_total(db)

    output = capsys.readouterr().out

    assert 'No contributions have been made yet.' in output

# --------------------------------------------------
# Integer storage
# --------------------------------------------------
def test_contributions_are_stored_as_integers(db, member):
    insert_contribution(db, member, 1050, '2026-09-01')

    amount_type = db.execute("""
        SELECT typeof(amount_cents)
        FROM contributions
    """).fetchone()[0]

    assert amount_type == 'integer'