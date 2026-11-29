import pytest
from shared_pockets.ui import (
    validate_menu_selection,
    format_menu_options,
)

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