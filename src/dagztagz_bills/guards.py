"""Refuse text that looks like an account number, card number, or SSN.

This is a best-effort filter on free-text fields. It is not a data loss
prevention system. It catches the common shapes and nothing else.
"""

from __future__ import annotations

import re

NOTICE = (
    "dagztagz-bills is an organizing tool. It is not financial, legal, tax, or "
    "debt-relief advice. Confirm court-ordered payments with the court clerk."
)

# Dates are removed before the digit check so 2026-12-12 is not read as a number.
_DATE_ISO = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_DATE_US = re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b")
_SSN = re.compile(r"(?<!\d)\d{3}[- ]?\d{2}[- ]?\d{4}(?!\d)")
_DIGIT_RUN = re.compile(r"(?<!\d)(?:\d[ -]?){8,}(?!\d)")


class SensitiveDataError(ValueError):
    """Raised when text looks like an account number, card number, or SSN."""


def check_text(label: str, text: str | None) -> None:
    """Raise SensitiveDataError when text looks like an SSN or long number."""
    if not text:
        return
    cleaned = _DATE_US.sub(" ", _DATE_ISO.sub(" ", str(text)))
    if _SSN.search(cleaned):
        raise SensitiveDataError(
            f"{label} looks like a Social Security number. "
            "This tool does not store SSNs. Remove it."
        )
    if _DIGIT_RUN.search(cleaned):
        raise SensitiveDataError(
            f"{label} contains a run of 8 or more digits, which looks like an "
            "account, card, routing, or phone number. This tool does not store "
            "those. Remove it, or keep only the last 4 digits."
        )
