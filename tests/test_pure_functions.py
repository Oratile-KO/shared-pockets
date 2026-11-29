import pytest

from shared_pockets.repayments import allocate_repayment
from shared_pockets.loans import validate_loan_amount
from shared_pockets.ui import (
    validate_menu_selection,
    format_menu_options,
)
# --------------------------------------------------
# ALLOCATE REPAYMENT
# --------------------------------------------------

@pytest.fixture
def loans():
    return [
        {"loan_id": "L001", "outstanding": 300.0},
        {"loan_id": "L002", "outstanding": 500.0},
    ]


def test_allocate_repayment_across_multiple_loans(loans):
    result = allocate_repayment(400, loans)

    assert result == [
        ("L001", 300.0),
        ("L002", 100.0),
    ]


def test_allocate_repayment_partial_first_loan(loans):
    result = allocate_repayment(200, loans)

    assert result == [
        ("L001", 200.0),
    ]


def test_allocate_repayment_exact_first_loan(loans):
    result = allocate_repayment(300, loans)

    assert result == [
        ("L001", 300.0),
    ]


def test_allocate_repayment_exceeding_total_outstanding(loans):
    result = allocate_repayment(1000, loans)

    assert result == [
        ("L001", 300.0),
        ("L002", 500.0),
    ]


def test_allocate_repayment_with_no_loans():
    result = allocate_repayment(400, [])

    assert result == []


# --------------------------------------------------
# VALIDATE LOAN AMOUNT
# --------------------------------------------------

@pytest.mark.parametrize(
    "amount, expected",
    [
        ("100", 100.0),
        ("250.50", 250.50),
        ("0.50", 0.50),
        (100, 100.0),
    ],
)
def test_validate_loan_amount_accepts_valid_amounts(amount, expected):
    assert validate_loan_amount(amount) == expected


@pytest.mark.parametrize(
    "amount",
    [
        "abc",
        "",
        " ",
    ],
)
def test_validate_loan_amount_rejects_non_numeric_input(amount):
    with pytest.raises(ValueError):
        validate_loan_amount(amount)


@pytest.mark.parametrize(
    "amount",
    [
        "0",
        "0.0",
        "-1",
        "-250.50",
    ],
)
def test_validate_loan_amount_rejects_zero_and_negative_amounts(amount):
    with pytest.raises(ValueError):
        validate_loan_amount(amount)


# --------------------------------------------------
# FORMAT MENU OPTIONS
# --------------------------------------------------

@pytest.mark.parametrize(
    "valid_options, expected",
    [
        ([1], "1"),
        ([1, 2], "1 or 2"),
        ([1, 2, 3], "1, 2 or 3"),
        ([1, 2, 3, 4], "1, 2, 3 or 4"),
    ],
)
def test_format_menu_options(valid_options, expected):
    assert format_menu_options(valid_options) == expected


# --------------------------------------------------
# VALIDATE MENU SELECTION
# --------------------------------------------------

@pytest.mark.parametrize(
    "user_input, expected",
    [
        ("1", 1),
        ("2", 2),
        ("3", 3),
    ],
)
def test_validate_menu_selection_accepts_valid_options(
    user_input, expected
):
    result = validate_menu_selection(
        lambda: user_input,
        [1, 2, 3],
    )

    assert result == expected


@pytest.mark.parametrize(
    "user_input",
    [
        "abc",
        "",
        " ",
        "1.5",
        "0",
        "4",
    ],
)
def test_validate_menu_selection_rejects_invalid_options(user_input):
    with pytest.raises(ValueError):
        validate_menu_selection(
            lambda: user_input,
            [1, 2, 3],
        )
