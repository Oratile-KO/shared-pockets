import pytest, sqlite3

from unittest.mock import patch, call, Mock

from shared_pockets.contributions import (
    add_contribution,
    validate_contribution_amount,
    insert_contribution,
    ask_member_db_id
)

def test_add_contribution_current_behavior(db, member):

    with patch('builtins.input', side_effect=["M001", "200"]):
        add_contribution(db)

    contribution = db.execute("""
        SELECT member_id, amount
        FROM contributions
    """).fetchone()

    contributions_recorded = db.execute("""
        SELECT COUNT(*)
        FROM contributions
    """).fetchone()[0]

    assert contribution['member_id'] == member
    assert contribution['amount'] == 200.0
    assert contributions_recorded == 1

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

def test_add_contribution_invalid_member_then_valid_member(db, member):

    with patch('builtins.input', side_effect=["M002", "M001", "200"]) as mock_input:
        with patch('builtins.print') as mock_print:
            add_contribution(db)

    contribution = db.execute("""
        SELECT member_id, amount
        FROM contributions
    """).fetchone()

    contributions_recorded = db.execute("""
        SELECT COUNT(*)
        FROM contributions
    """).fetchone()[0]

    assert contribution['member_id'] == member
    assert contribution['amount'] == 200.0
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
        SELECT member_id, amount
        FROM contributions
    """).fetchone()

    contributions_recorded = db.execute("""
        SELECT COUNT(*)
        FROM contributions
    """).fetchone()[0]

    assert contribution['member_id'] == member
    assert contribution['amount'] == 200.0
    assert contributions_recorded == 1

def test_reject_contribution_amount_below_limit():
    amount = '0.0'

    with pytest.raises(
        ValueError,
        match='Amount must be greater than R0, please try again!'
    ):
        validate_contribution_amount(amount)

def test_reject_invalid_contribution_amount_custom_message():
    amount = 'abc'

    with pytest.raises(
        ValueError,
        match='Invalid amount. Please enter a numeric value!'
    ):
        validate_contribution_amount(amount)

def test_accept_valid_contribution_amount():
    amount = '234.60'
    expected_amount = 234.6

    contribution_amount = validate_contribution_amount(amount)

    assert contribution_amount == expected_amount

def test_add_contribution_database_error_rollback(db, member):

    db.execute("""
        CREATE TRIGGER fail_contribution_insert
        BEFORE INSERT ON contributions
        BEGIN
            SELECT RAISE(ABORT, 'Simulated contribution failure');
        END;
    """)

    database = Mock(wraps=db)

    with patch('builtins.input', side_effect=["M001", "215"]) as mock_input:
        with pytest.raises(
            sqlite3.IntegrityError,
            match='Simulated contribution failure'
        ):
            add_contribution(database)

    members = db.execute("""
        SELECT id, name
        FROM members
    """).fetchall()[0]

    members_count = db.execute("""
        SELECT COUNT(*)
        FROM members
    """).fetchone()[0]

    contributions_count = db.execute("""
        SELECT COUNT(*)
        FROM contributions
    """).fetchone()[0]

    database.rollback.assert_called_once()

    assert mock_input.call_count == 2
    assert members_count == 1
    assert contributions_count == 0
    assert members["id"] == member
    assert members["name"] == 'Alice'

def test_valid_insert_contributions(db, member):

    amount = 250
    date = '2026-09-01'

    insert_contribution(db, member, amount, date)

    contribution = db.execute("""
        SELECT member_id, amount, date
        FROM contributions
    """).fetchone()

    contributions_count = db.execute("""
        SELECT COUNT(*)
        FROM contributions
    """).fetchone()[0]

    assert contribution['member_id'] == member
    assert contribution['amount'] == amount
    assert contribution['date'] == date
    assert contributions_count == 1

def test_insert_contributions_rollback(db, member):

    amount = 250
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
        insert_contribution(database, member, amount, date)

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

def test_invalid_amount_then_valid_amount_in_full_function(db, member):

    with patch('builtins.input', side_effect=['M001', 'abc', '200']) as mock_input:
        with patch('builtins.print') as mock_print:
            add_contribution(db)

    number_of_contributions = db.execute("""
        SELECT COUNT(*)
        FROM contributions
    """).fetchone()[0]

    contribution = db.execute("""
        SELECT member_id, amount
        FROM contributions
    """).fetchone()

    assert mock_input.call_count == 3
    assert number_of_contributions == 1
    assert contribution['amount'] == 200.0
    assert contribution['member_id'] == member

    assert mock_print.call_args_list == [
        call('Invalid amount. Please enter a numeric value!'),
        call('Contribution added successfully!')
    ]

@pytest.mark.parametrize(
    "amount, expected",
    [
        # Accepted amounts
        ("10", 10.0),
        ("10.5", 10.5),
        ("10.50", 10.50),
        ("0.50", 0.50),
        pytest.param("R10", 10.0, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator does not accept R-prefixed amounts"
        )),
        pytest.param("r10", 10.0, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator does not accept R-prefixed amounts"
        )),
        pytest.param("R 10.50", 10.50, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator does not accept R-prefixed amounts"
        )),
        (" 10 ", 10.0),

        # Rejected amounts
        ("", None),
        (" ", None),
        ("abc", None),
        ("0", None),
        ("0.00", None),
        ("-5", None),
        pytest.param("+100", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator accepts explicit plus signs"
        )),
        pytest.param("1_000", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator accepts underscores"
        )),
        pytest.param("1e3", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator accepts scientific notation"
        )),
        pytest.param("1E3", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator accepts scientific notation"
        )),
        pytest.param("nan", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator accepts NaN"
        )),
        pytest.param("inf", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator accepts infinity"
        )),
        pytest.param(".5", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator accepts amounts without leading zero"
        )),
        pytest.param("5.", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator accepts amounts without decimal digits"
        )),
        ("1,000", None),
        ("1 000", None),
        ("100,50", None),
        pytest.param("0.001", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator accepts more than two decimal places"
        )),
        pytest.param("10.005", None, marks=pytest.mark.xfail(
            strict=True, reason="M1: Contribution validator accepts more than two decimal places"
        )),
        ("R-10", None),
        ("10R", None),
        ("RR10", None),
    ],
)
def test_validate_contribution_amount_format(amount, expected):
    if expected is None:
        with pytest.raises(ValueError):
            validate_contribution_amount(amount)
    else:
        assert validate_contribution_amount(amount) == expected