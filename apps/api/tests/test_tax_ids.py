import pytest

from app.domain.tax_ids import check_tax_identity, is_valid_gstin, is_valid_pan, is_valid_state_code

GOOD_GSTIN = "27ABCDE1234F1Z5"


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        (GOOD_GSTIN, True),
        ("29AAAAA0000A1Z5", True),
        ("99ABCDE1234F1Z5", True),
        ("00ABCDE1234F1Z5", False),  # state 00 does not exist
        ("39ABCDE1234F1Z5", False),
        ("27ABCDE1234F0Z5", False),  # entity code cannot be 0
        ("27ABCDE1234F1X5", False),  # 14th character must be Z
        ("27abcde1234f1z5", False),  # callers normalise case first
        ("27ABCDE1234F1Z", False),  # too short
        ("", False),
    ],
)
def test_gstin_format(value: str, ok: bool) -> None:
    assert is_valid_gstin(value) is ok


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        ("ABCDE1234F", True),
        ("ABCDE12345", False),
        ("ABCD1234FF", False),
        ("abcde1234f", False),
        ("", False),
    ],
)
def test_pan_format(value: str, ok: bool) -> None:
    assert is_valid_pan(value) is ok


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        ("01", True),
        ("27", True),
        ("38", True),
        ("97", True),
        ("99", True),
        ("00", False),
        ("39", False),
        ("7", False),
    ],
)
def test_state_code(value: str, ok: bool) -> None:
    assert is_valid_state_code(value) is ok


@pytest.mark.parametrize(
    ("gstin", "pan", "state", "expected"),
    [
        (None, None, None, {}),
        (GOOD_GSTIN, "ABCDE1234F", "27", {}),
        (GOOD_GSTIN, None, None, {}),
        (
            GOOD_GSTIN,
            None,
            "29",
            {"gstin": "The first two digits of the GSTIN must match the state code"},
        ),
        ("bad", None, None, {"gstin": "GSTIN must be 15 characters, for example 27ABCDE1234F1Z5"}),
        (
            None,
            "bad",
            "00",
            {"pan": "PAN must look like ABCDE1234F", "state_code": "Not a valid GST state code"},
        ),
    ],
)
def test_check_tax_identity(
    gstin: str | None, pan: str | None, state: str | None, expected: dict[str, str]
) -> None:
    assert check_tax_identity(gstin, pan, state) == expected
