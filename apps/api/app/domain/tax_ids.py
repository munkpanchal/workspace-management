"""GSTIN, PAN and GST state code checks. Format only: no external lookups."""

import re

GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")

# 01-38 are states and union territories; 97 is "other territory", 99 is centre jurisdiction.
VALID_STATE_CODES = frozenset({f"{n:02d}" for n in range(1, 39)} | {"97", "99"})


def is_valid_state_code(value: str) -> bool:
    return value in VALID_STATE_CODES


def is_valid_pan(value: str) -> bool:
    return PAN_RE.fullmatch(value) is not None


def is_valid_gstin(value: str) -> bool:
    return GSTIN_RE.fullmatch(value) is not None and value[:2] in VALID_STATE_CODES


def check_tax_identity(
    gstin: str | None, pan: str | None, state_code: str | None
) -> dict[str, str]:
    """Return {field: message} for every problem; empty means valid.

    A GSTIN carries its state in the first two digits, so it must agree with state_code.
    """
    errors: dict[str, str] = {}
    if state_code is not None and not is_valid_state_code(state_code):
        errors["state_code"] = "Not a valid GST state code"
    if pan is not None and not is_valid_pan(pan):
        errors["pan"] = "PAN must look like ABCDE1234F"
    if gstin is not None:
        if not is_valid_gstin(gstin):
            errors["gstin"] = "GSTIN must be 15 characters, for example 27ABCDE1234F1Z5"
        elif state_code is not None and gstin[:2] != state_code:
            errors["gstin"] = "The first two digits of the GSTIN must match the state code"
    return errors
