import re, decimal

MAX_AMOUNT = 1_000_000
AMOUNT_PATTERN = r"(R ?)?([0-9]{1,7}([.][0-9]{1,2})?)"
FORMAT_HINT = (
    "Please enter an amount using digits and up to two decimals, "
    "with no commas or spaces inside the number, e.g. 1500 or R1500.50."
)

def extract_amount_digits(amount_text):
    if not isinstance(amount_text, str):
        raise TypeError("Amount must be entered as text.")

    match = re.fullmatch(AMOUNT_PATTERN, amount_text, re.I)

    if not match:
        raise ValueError(FORMAT_HINT)

    return match.group(2)

def parse_amount(amount_text):
    amount_clean = extract_amount_digits(amount_text)
    amount_decimal = decimal.Decimal(amount_clean)

    if amount_decimal <= 0:
        raise ValueError("Amount must be greater than R0.00")

    if amount_decimal > MAX_AMOUNT:
        raise ValueError(f"Amount cannot exceed R{MAX_AMOUNT:,}.")

    return int(amount_decimal * 100)

def format_amount(amount_cents):
    if isinstance(amount_cents, bool) or not isinstance(amount_cents, int):
        raise TypeError("Amount must be an integer representing cents.")

    sign = "-" if amount_cents < 0 else ""
    rand, cents = divmod(abs(amount_cents), 100)

    return f"{sign}R{rand:,}.{cents:02d}"