"""Refuse text that looks like an account number, card number, or SSN.

This is a best-effort filter on free-text fields. It is not a data loss
prevention system. It catches the common shapes and nothing else. The limits
are listed in docs/audits/2026-12-security-audit.md.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date

NOTICE = (
    "dagztagz-bills is an organizing tool. It is not financial, legal, tax, or "
    "debt-relief advice. Confirm court-ordered payments with the court clerk."
)

COURT_REMINDER = (
    "Court-ordered payments: confirm the amount, due date, and how to pay with the "
    "court clerk. This tool cannot know what a court requires."
)

# Real dates are removed before the digit check so 2026-12-12 is not read as a
# number. A date-shaped group that is not a real date (1234-56-78) is kept.
_DATE_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
_DATE_US = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})(?!\d)")
_SSN = re.compile(r"(?<!\d)\d{3}[-. ]\d{2}[-. ]\d{4}(?!\d)|(?<!\d)\d{9}(?!\d)")
_DIGIT_RUN = re.compile(r"(?<!\d)(?:\d[ -]?){8,}(?!\d)")

# Characters that are removed or turned into a plain separator before matching.
_INVISIBLE = re.compile(r"[\u00ad\u200b-\u200f\u2060\ufeff]")
_SEPARATORS = re.compile(r"[\s\u2010-\u2015\u2212_]+")  # whitespace, dashes, underscore
_GROUP_DOT_SLASH = re.compile(r"(?<=\d{3})[./](?=\d{2,})")  # 1234.5678, 123.45.6789

_BAD_CHARS = {
    "\u2028", "\u2029", "\u202a", "\u202b", "\u202c", "\u202d", "\u202e",
    "\u2066", "\u2067", "\u2068", "\u2069",
}


class SensitiveDataError(ValueError):
    """Raised when text looks like an account number, card number, or SSN."""


def _valid_iso(m: re.Match[str]) -> str:
    y, mo, d = (int(g) for g in m.groups())
    try:
        date(y, mo, d)
    except ValueError:
        return m.group(0)
    return " " if 1900 <= y <= 2200 else m.group(0)


def _valid_us(m: re.Match[str]) -> str:
    mo, d, y = (int(g) for g in m.groups())
    y = y + 2000 if y < 100 else y
    try:
        date(y, mo, d)
    except ValueError:
        return m.group(0)
    return " "


def normalize_for_match(text: str) -> str:
    """Fold look-alike digits and separators so the patterns see one alphabet."""
    t = unicodedata.normalize("NFKC", str(text))
    t = _INVISIBLE.sub("", t)
    t = _DATE_US.sub(_valid_us, _DATE_ISO.sub(_valid_iso, t))
    t = _GROUP_DOT_SLASH.sub("-", t)
    return _SEPARATORS.sub(" ", t)


def has_control_characters(text: str) -> bool:
    return any(unicodedata.category(c) == "Cc" or c in _BAD_CHARS for c in text)


def check_text(label: str, text: str | None) -> None:
    """Raise SensitiveDataError when text looks like an SSN or long number."""
    if not text:
        return
    cleaned = normalize_for_match(text)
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
