import pytest
from shared_pockets.loans import validate_loan_amount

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