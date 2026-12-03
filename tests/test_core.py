from datetime import date
from decimal import Decimal

import pytest

from dagztagz_bills.core import (
    BillsError, due_dates, normalize, parse_money, parse_rule, occurrences,
)


def mk(rule, start="2026-01-01"):
    return normalize({"bills": [{"name": "X", "amount": "10", "due": rule, "start": start}]})["bills"][0]


def test_parse_rule():
    assert parse_rule("monthly:15") == {"type": "monthly", "day": 15}
    assert parse_rule("once:2027-01-01") == {"type": "once", "date": "2027-01-01"}
    assert parse_rule("yearly:12-12") == {"type": "yearly", "month": 12, "day": 12}
    for bad in ("monthly:0", "monthly:32", "weekly:1", "yearly:13-01", "once:soon", "monthly:x"):
        with pytest.raises(BillsError):
            parse_rule(bad)


def test_monthly_clamps_to_month_end():
    b = mk({"type": "monthly", "day": 31})
    got = due_dates(b, date(2027, 1, 1), date(2027, 4, 30))
    assert got == [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30)]


def test_yearly_leap_day_clamps():
    b = mk({"type": "yearly", "month": 2, "day": 29})
    got = due_dates(b, date(2027, 1, 1), date(2028, 12, 31))
    assert got == [date(2027, 2, 28), date(2028, 2, 29)]


def test_once_and_start_date():
    b = mk({"type": "once", "date": "2027-01-05"}, start="2027-01-06")
    assert due_dates(b, date(2026, 1, 1), date(2028, 1, 1)) == []
    b = mk({"type": "once", "date": "2027-01-05"})
    assert due_dates(b, date(2026, 1, 1), date(2028, 1, 1)) == [date(2027, 1, 5)]


def test_monthly_respects_start_and_year_wrap():
    b = mk({"type": "monthly", "day": 1}, start="2027-01-01")
    got = due_dates(b, date(2026, 11, 1), date(2027, 3, 1))
    assert got == [date(2027, 1, 1), date(2027, 2, 1), date(2027, 3, 1)]
    b = mk({"type": "monthly", "day": 15}, start="2026-11-20")
    assert due_dates(b, date(2026, 1, 1), date(2027, 1, 31)) == [date(2026, 12, 15), date(2027, 1, 15)]


def test_money_parsing():
    assert parse_money("$1,234.5") == Decimal("1234.50")
    for bad in ("0", "-5", "abc", "nan", "inf"):
        with pytest.raises(BillsError):
            parse_money(bad)


def test_partial_payment_remaining():
    b = mk({"type": "monthly", "day": 15})
    b["payments"].append({"date": "2026-02-01", "amount": "4.00", "for": "2026-02-15", "note": ""})
    occ = [o for o in occurrences(b, date(2026, 2, 1), date(2026, 2, 28))][0]
    assert occ.remaining == Decimal("6.00") and not occ.settled


def test_normalize_rejects_bad_input():
    with pytest.raises(BillsError):
        normalize({"bills": [{"name": "A", "amount": "1", "due": {"type": "monthly", "day": 1}, "category": "crypto"}]})
    with pytest.raises(BillsError):
        normalize({"bills": [{"name": "", "amount": "1", "due": {"type": "monthly", "day": 1}}]})
    with pytest.raises(BillsError):
        normalize({"schema": "other/v9", "bills": []})
    with pytest.raises(BillsError):
        normalize({"bills": [{"name": "A", "amount": "1", "due": {"type": "monthly", "day": 1}},
                             {"name": "A", "amount": "1", "due": {"type": "monthly", "day": 1}}]})
