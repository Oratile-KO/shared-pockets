import decimal

import pytest
from shared_pockets.money import (
    MAX_AMOUNT,
    format_amount,
    parse_amount,
    extract_amount_digits,
)

# ---------------------------------------------------------------------------
# Accepted inputs -> expected cents
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text, expected_cents",
    [
        ("10.50", 1050),
        ("10.5", 1050),
        ("0.29", 29),
        ("0.01", 1),
        ("10", 1000),
        ("R 10.50", 1050),
        ("R10.50", 1050),      # space after R is optional
        ("r 10.50", 1050),     # case-insensitive R
        ("R 10", 1000),
        ("999999.99", 99_999_999),
        ("1000000", MAX_AMOUNT * 100),
        ("1000000.00", MAX_AMOUNT * 100),
    ],
)
def test_parse_amount_accepts(text, expected_cents):
    assert parse_amount(text) == expected_cents

def test_leading_zeros_are_accepted():
    assert parse_amount("007") == 700

def test_leading_zeros_count_towards_digit_limit():
    with pytest.raises(ValueError):
        parse_amount("00000001")

# ---------------------------------------------------------------------------
# Rejected inputs -> ValueError
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text",
    [
        # Negative / sign (pattern does not allow sign)
        "-1",
        "-10.50",
        "R -10.50",

        # Too many decimal places
        "10.505",
        "10.1234",
        "10.",
        ".50",
        "R .50",

        # Too many digits (pattern allows max 7)
        "12345678",
        "99999999",

        # Malformed
        "abc",
        "",
        " ",
        "R",
        "R ",
        "R 1.2.3",
        "10,",
        "R10,50",
        "R  10",     # two spaces after R
        "1e3",
        "10.5.5",

        # From the 03 Dec 2026 "Amounts have at most two decimal places" decision
        "nan",
        "inf",
        "-inf",
        "1_000",
        "+10",
        "1,000",     # thousands separator (comma)
        "1 000",     # thousands separator (space)

        # Non-ASCII digits
        "١٠",       # Arabic-Indic digits
        "１０",      # Full-width digits

        # Malformed currency symbol
        "10R",
        "RR10",
        "R-10",
        "R+10",

        # Whitespace variants
        "\t10",
        "10 ",
    ],
)
def test_parse_amount_rejects(text):
    with pytest.raises(ValueError):
        parse_amount(text)


@pytest.mark.parametrize(
    "bad",
    [None, 10, 10.50, [], {}, decimal.Decimal("10"), True, False],
)
def test_parse_amount_rejects_non_string(bad):
    with pytest.raises(TypeError):
        parse_amount(bad)


# ---------------------------------------------------------------------------
# Zero cases, called out explicitly
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("text", ["0", "0.00", "R0"])
def test_zero_is_rejected(text):
    with pytest.raises(ValueError):
        parse_amount(text)


# ---------------------------------------------------------------------------
# Boundary at MAX_AMOUNT
# ---------------------------------------------------------------------------
def test_exactly_at_max_is_accepted():
    assert parse_amount("1000000") == MAX_AMOUNT * 100
    assert parse_amount("1000000.00") == MAX_AMOUNT * 100

def test_one_cent_above_max_is_rejected():
    with pytest.raises(ValueError):
        parse_amount("1000000.01")

# ---------------------------------------------------------------------------
# Direct calls without caller-side stripping
# ---------------------------------------------------------------------------
def test_leading_space_rejected_without_caller_strip():
    # extract_amount_digits does not strip; caller is expected to.
    with pytest.raises(ValueError):
        parse_amount(" 10")

def test_trailing_newline_rejected():
    with pytest.raises(ValueError):
        parse_amount("10\n")

# ---------------------------------------------------------------------------
# format_amount
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "cents, expected",
    [
        (0, "R0.00"),
        (5, "R0.05"),
        (99, "R0.99"),
        (100, "R1.00"),
        (150000, "R1,500.00"),
        (-1050, "-R10.50"),
    ],
)
def test_format_amount(cents, expected):
    assert format_amount(cents) == expected

@pytest.mark.parametrize(
        "bad", 
        [True, False, "100", 10.5, None, decimal.Decimal("100")]
)
def test_format_amount_rejects_non_int(bad):
    with pytest.raises(TypeError):
        format_amount(bad)

@pytest.mark.parametrize(
        "text",
        ["1,000", "1 000", "R1,500.00"]
)
def test_format_error_explains_separators(text):
    with pytest.raises(ValueError, match="no commas or spaces"):
        parse_amount(text)
# ---------------------------------------------------------------------------
# Round trip: format_amount(parse_amount(x)) must re-parse to the same cents
# ---------------------------------------------------------------------------
ROUND_TRIP_BELOW_THRESHOLD = [
    "10.50", "10.5", "0.29", "0.01", "10",
    "R 10.50", "R 10", "999.99",
]

@pytest.mark.parametrize("text", ROUND_TRIP_BELOW_THRESHOLD)
def test_round_trip_below_threshold(text):
    cents = parse_amount(text)
    formatted = format_amount(cents)
    assert "," not in formatted
    assert parse_amount(formatted) == cents

# ---------------------------------------------------------------------------
# Extra: format_amount output for any accepted value must itself be parseable
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("cents", [1, 29, 100, 1050, 9999, 99_999])
def test_format_amount_output_is_parseable_below_threshold(cents):
    assert parse_amount(format_amount(cents)) == cents

@pytest.mark.parametrize(
    "cents",
    [100_000, 99_999_999, MAX_AMOUNT * 100],
)
def test_format_amount_output_with_commas_is_not_parseable(cents):
    formatted = format_amount(cents)

    assert "," in formatted

    with pytest.raises(ValueError):
        parse_amount(formatted)

# ---------------------------------------------------------------------------
# Indirect coverage of the helper, in case anyone rewires them
# ---------------------------------------------------------------------------
def test_extract_amount_digits_returns_clean_text():
    assert extract_amount_digits("R 10.50") == "10.50"
    assert extract_amount_digits("R10.50") == "10.50"
    assert extract_amount_digits("10.50") == "10.50"
    assert extract_amount_digits("r 10.50") == "10.50"
