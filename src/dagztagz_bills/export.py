"""ICS and CSV export. Pure functions that return text."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from .core import Occurrence, money, rule_text
from .guards import COURT_REMINDER, NOTICE

_CSV_TRIGGERS = ("=", "+", "-", "@", "\t", "\r")


def csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formulas in text by prefixing a quote.

    Numbers, booleans, and decimals are written as they are, so a negative
    number is not turned into text.
    """
    if value is None:
        return ""
    if isinstance(value, (bool, int, Decimal)):
        return str(value)
    s = str(value)
    if s.startswith(_CSV_TRIGGERS):
        return "'" + s
    return s


def to_csv(header: list[str], rows: list[list[Any]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    for r in rows:
        w.writerow([csv_cell(c) for c in r])
    return buf.getvalue()


def bills_csv(data: dict[str, Any]) -> str:
    header = ["id", "name", "category", "amount", "due_rule", "start", "autopay",
              "active", "due_unconfirmed", "notes"]
    rows = [
        [b["id"], b["name"], b["category"], b["amount"], rule_text(b["due"]), b["start"],
         b["autopay"], b["active"], b["due_unconfirmed"], b["notes"]]
        for b in data["bills"]
    ]
    return to_csv(header, rows)


def payments_csv(data: dict[str, Any]) -> str:
    header = ["bill_id", "bill", "paid_date", "amount", "applied_to_due_date", "note", "logged_at"]
    rows = []
    for b in data["bills"]:
        for p in b["payments"]:
            rows.append([b["id"], b["name"], p["date"], p["amount"], p["for"], p["note"],
                         p.get("logged_at", "")])
    rows.sort(key=lambda r: (r[2], r[0]))
    return to_csv(header, rows)


def upcoming_csv(occs: list[Occurrence], today: date) -> str:
    header = ["due_date", "days_left", "bill", "category", "amount", "paid", "remaining",
              "autopay", "due_unconfirmed"]
    rows = [
        [o.due.isoformat(), (o.due - today).days, o.bill["name"], o.bill["category"],
         o.amount, o.paid, o.remaining, o.bill["autopay"], o.bill["due_unconfirmed"]]
        for o in occs
    ]
    return to_csv(header, rows)


# ------------------------------------------------------------------------ ICS


def _esc(text: str) -> str:
    return (
        text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
        .replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")
    )


def _fold(line: str) -> list[str]:
    """Fold to 75 octets per RFC 5545, without splitting a UTF-8 character."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return [line]
    out, cur, cur_len = [], "", 0
    limit = 75
    for ch in line:
        n = len(ch.encode("utf-8"))
        if cur_len + n > limit:
            out.append(cur)
            cur, cur_len, limit = " " + ch, 1 + n, 75
        else:
            cur += ch
            cur_len += n
    out.append(cur)
    return out


def to_ics(occs: list[Occurrence], now: datetime | None = None) -> str:
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//DagzTagz//dagztagz-bills//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Bills and deadlines",
    ]
    for o in occs:
        b = o.bill
        tags = []
        if b["autopay"]:
            tags.append("autopay")
        if b["due_unconfirmed"]:
            tags.append("date not confirmed")
        summary = f"{b['name']} due {money(o.remaining)}" + (f" ({', '.join(tags)})" if tags else "")
        desc = [f"Category: {b['category']}", f"Amount due: {money(o.amount)}"]
        if o.paid:
            desc.append(f"Already paid: {money(o.paid)}")
        if b["notes"]:
            desc.append(f"Notes: {b['notes']}")
        if b["category"] == "court/legal":
            desc.append(COURT_REMINDER)
        desc.append(NOTICE)
        end = o.due + timedelta(days=1)
        ev = [
            "BEGIN:VEVENT",
            f"UID:{b['id']}-{o.due.isoformat()}@dagztagz-bills.local",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{o.due:%Y%m%d}",
            f"DTEND;VALUE=DATE:{end:%Y%m%d}",
            f"SUMMARY:{_esc(summary)}",
            f"DESCRIPTION:{_esc(chr(10).join(desc))}",
            "TRANSP:TRANSPARENT",
        ]
        # Alarms fire at 9:00 local time: three days before, and on the day.
        for trig, label in (("-P2DT15H", "is due in 3 days"), ("PT9H", "is due today")):
            ev += [
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"TRIGGER:{trig}",
                f"DESCRIPTION:{_esc(b['name'] + ' ' + label)}",
                "END:VALARM",
            ]
        ev.append("END:VEVENT")
        lines += ev
    lines.append("END:VCALENDAR")
    folded: list[str] = []
    for ln in lines:
        folded += _fold(ln)
    return "\r\n".join(folded) + "\r\n"
