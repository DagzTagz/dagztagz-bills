"""Data model, due-date math, and storage. Standard library only."""

from __future__ import annotations

import calendar
import json
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterator

from .guards import SensitiveDataError, check_text as _check_text

SCHEMA = "dagztagz-bills/v1"
CATEGORIES = ("housing", "loan", "tax", "insurance", "court/legal", "utility", "other")
MAX_OCCURRENCES = 2000  # hard stop for any occurrence loop


class BillsError(Exception):
    """A user-facing error. The CLI prints it and exits 1."""


def check_text(label: str, text: Any) -> None:
    try:
        _check_text(label, None if text is None else str(text))
    except SensitiveDataError as exc:
        raise BillsError(str(exc)) from None


# ---------------------------------------------------------------- money, dates


def parse_money(value: Any, label: str = "amount") -> Decimal:
    text = str(value).strip().replace("$", "").replace(",", "")
    try:
        d = Decimal(text)
    except InvalidOperation:
        raise BillsError(f"{label}: not a number: {value!r}") from None
    if not d.is_finite():
        raise BillsError(f"{label}: not a number: {value!r}")
    if d <= 0:
        raise BillsError(f"{label}: must be greater than zero")
    return d.quantize(Decimal("0.01"))


def money(d: Decimal) -> str:
    return f"${d:,.2f}"


def parse_date(value: Any, label: str = "date") -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        raise BillsError(f"{label}: expected YYYY-MM-DD, got {value!r}") from None


def _clamp(year: int, month: int, day: int) -> date:
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def add_months(d: date, n: int) -> tuple[int, int]:
    idx = d.year * 12 + (d.month - 1) + n
    return idx // 12, idx % 12 + 1


# ------------------------------------------------------------------- due rules


def parse_rule(text: str) -> dict[str, Any]:
    """Parse 'monthly:15', 'once:2027-01-01', or 'yearly:12-12'."""
    kind, _, rest = str(text).partition(":")
    kind = kind.strip().lower()
    rest = rest.strip()
    if kind == "monthly":
        if not rest.isdigit() or not 1 <= int(rest) <= 31:
            raise BillsError("monthly rule needs a day 1-31, for example monthly:15")
        return {"type": "monthly", "day": int(rest)}
    if kind == "once":
        return {"type": "once", "date": parse_date(rest, "once rule").isoformat()}
    if kind == "yearly":
        m = re.fullmatch(r"(\d{1,2})-(\d{1,2})", rest)
        if not m:
            raise BillsError("yearly rule needs MM-DD, for example yearly:12-12")
        month, day = int(m.group(1)), int(m.group(2))
        if not 1 <= month <= 12 or not 1 <= day <= 31:
            raise BillsError("yearly rule: month 1-12 and day 1-31")
        return {"type": "yearly", "month": month, "day": day}
    raise BillsError("due rule must be monthly:DAY, once:YYYY-MM-DD, or yearly:MM-DD")


def validate_rule(rule: Any) -> dict[str, Any]:
    if not isinstance(rule, dict) or "type" not in rule:
        raise BillsError("due must be a mapping with a type")
    t = rule["type"]
    if t == "monthly":
        return parse_rule(f"monthly:{rule.get('day')}")
    if t == "once":
        return parse_rule(f"once:{rule.get('date')}")
    if t == "yearly":
        return parse_rule(f"yearly:{rule.get('month')}-{rule.get('day')}")
    raise BillsError(f"unknown due type: {t!r}")


def rule_text(rule: dict[str, Any]) -> str:
    t = rule["type"]
    if t == "monthly":
        return f"monthly, day {rule['day']}"
    if t == "once":
        return f"once, {rule['date']}"
    return f"yearly, {rule['month']:02d}-{rule['day']:02d}"


# ---------------------------------------------------------------------- models


@dataclass
class Occurrence:
    bill: dict[str, Any]
    due: date
    amount: Decimal
    paid: Decimal

    @property
    def remaining(self) -> Decimal:
        return max(self.amount - self.paid, Decimal("0.00"))

    @property
    def settled(self) -> bool:
        return self.paid >= self.amount


def bill_amount(bill: dict[str, Any]) -> Decimal:
    return parse_money(bill["amount"])


def bill_start(bill: dict[str, Any]) -> date:
    return parse_date(bill["start"], "start")


def _raw_dates(bill: dict[str, Any], first: date) -> Iterator[date]:
    """Yield due dates on or after `first`, in order, with no upper bound."""
    rule = bill["due"]
    t = rule["type"]
    if t == "once":
        d = parse_date(rule["date"])
        if d >= first:
            yield d
        return
    if t == "monthly":
        n = 0
        while True:
            y, m = add_months(first.replace(day=1), n)
            d = _clamp(y, m, rule["day"])
            n += 1
            if d >= first:
                yield d
    else:
        y = first.year
        while True:
            d = _clamp(y, rule["month"], rule["day"])
            y += 1
            if d >= first:
                yield d


def due_dates(bill: dict[str, Any], first: date, last: date) -> list[date]:
    """Due dates in [max(first, bill start), last], bounded by MAX_OCCURRENCES."""
    first = max(first, bill_start(bill))
    out: list[date] = []
    for d in _raw_dates(bill, first):
        if d > last or len(out) >= MAX_OCCURRENCES:
            break
        out.append(d)
    return out


def paid_for(bill: dict[str, Any], due: date) -> Decimal:
    iso = due.isoformat()
    total = Decimal("0.00")
    for p in bill.get("payments", []):
        if str(p.get("for")) == iso:
            total += parse_money(p["amount"], "payment amount")
    return total


def occurrences(bill: dict[str, Any], first: date, last: date) -> list[Occurrence]:
    amt = bill_amount(bill)
    return [Occurrence(bill, d, amt, paid_for(bill, d)) for d in due_dates(bill, first, last)]


def earliest_unsettled(bill: dict[str, Any], today: date) -> Occurrence | None:
    """The oldest occurrence not fully paid, looking up to 400 days ahead."""
    for occ in occurrences(bill, bill_start(bill), today + timedelta(days=400)):
        if not occ.settled:
            return occ
    return None


def all_occurrences(
    data: dict[str, Any], today: date, horizon: date, include_overdue: bool = True
) -> list[Occurrence]:
    """Unsettled occurrences of active bills: overdue ones, then up to `horizon`."""
    out: list[Occurrence] = []
    for bill in data["bills"]:
        if not bill.get("active", True):
            continue
        for occ in occurrences(bill, bill_start(bill), horizon):
            if occ.settled:
                continue
            if occ.due < today and not include_overdue:
                continue
            out.append(occ)
    out.sort(key=lambda o: (o.due, o.bill["name"].lower()))
    return out


# --------------------------------------------------------------------- storage


def default_path() -> Path:
    env = os.environ.get("DAGZTAGZ_BILLS_FILE")
    if env:
        return Path(env).expanduser()
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "dagztagz-bills" / "bills.json"


def empty_data() -> dict[str, Any]:
    return {"schema": SCHEMA, "bills": []}


def _is_yaml(path: Path) -> bool:
    return path.suffix.lower() in (".yaml", ".yml")


def _yaml_module():
    try:
        import yaml  # type: ignore
    except ImportError:
        raise BillsError(
            "YAML needs the optional PyYAML package (pip install pyyaml), "
            "or use a .json data file."
        ) from None
    return yaml


def load(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise BillsError(f"no data file at {path}. Run: dagztagz-bills init")
    text = path.read_text(encoding="utf-8")
    try:
        if _is_yaml(path):
            raw = _yaml_module().safe_load(text)
        else:
            raw = json.loads(text)
    except BillsError:
        raise
    except Exception as exc:  # parse errors differ by library
        raise BillsError(f"could not read {path}: {exc}") from None
    return normalize(raw)


def normalize(raw: Any) -> dict[str, Any]:
    """Validate a loaded file and return it with defaults filled in."""
    if not isinstance(raw, dict) or not isinstance(raw.get("bills"), list):
        raise BillsError("data file must be a mapping with a 'bills' list")
    if raw.get("schema") not in (None, SCHEMA):
        raise BillsError(f"unsupported schema {raw.get('schema')!r}; expected {SCHEMA}")
    bills = []
    seen: set[str] = set()
    for i, b in enumerate(raw["bills"], 1):
        if not isinstance(b, dict):
            raise BillsError(f"bill #{i}: must be a mapping")
        name = str(b.get("name", "")).strip()
        if not name:
            raise BillsError(f"bill #{i}: name is required")
        bid = str(b.get("id") or slugify(name))
        if bid in seen:
            raise BillsError(f"duplicate bill id {bid!r}")
        seen.add(bid)
        cat = str(b.get("category", "other")).strip().lower()
        if cat not in CATEGORIES:
            raise BillsError(f"{name}: category must be one of {', '.join(CATEGORIES)}")
        payments = []
        for p in b.get("payments") or []:
            check_text(f"{name}: payment note", p.get("note"))
            payments.append(
                {
                    "date": parse_date(p.get("date"), f"{name}: payment date").isoformat(),
                    "amount": str(parse_money(p.get("amount"), f"{name}: payment amount")),
                    "for": parse_date(p.get("for"), f"{name}: payment for").isoformat(),
                    "note": str(p.get("note") or ""),
                }
            )
        check_text(f"{name}: name", name)
        check_text(f"{name}: notes", b.get("notes"))
        bills.append(
            {
                "id": bid,
                "name": name,
                "amount": str(parse_money(b.get("amount"), f"{name}: amount")),
                "due": validate_rule(b.get("due")),
                "start": parse_date(b.get("start"), f"{name}: start").isoformat()
                if b.get("start")
                else date.today().isoformat(),
                "category": cat,
                "autopay": bool(b.get("autopay", False)),
                "active": bool(b.get("active", True)),
                "due_unconfirmed": bool(b.get("due_unconfirmed", False)),
                "notes": str(b.get("notes") or ""),
                "payments": payments,
            }
        )
    return {"schema": SCHEMA, "bills": bills}


def save(path: Path, data: dict[str, Any]) -> None:
    """Write atomically. The file is 0600. A directory this call creates is 0700."""
    if not path.parent.exists():
        # Only a directory this call creates is set to 0700. An existing
        # directory (for example your home directory) is never changed.
        path.parent.mkdir(parents=True, mode=0o700)
        os.chmod(path.parent, 0o700)
    if _is_yaml(path):
        text = _yaml_module().safe_dump(data, sort_keys=False, allow_unicode=True)
    else:
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".bills-", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "bill"


def unique_id(data: dict[str, Any], name: str) -> str:
    base = slugify(name)
    ids = {b["id"] for b in data["bills"]}
    cand, n = base, 2
    while cand in ids:
        cand, n = f"{base}-{n}", n + 1
    return cand


def find_bill(data: dict[str, Any], ref: str) -> dict[str, Any]:
    ref_l = ref.strip().lower()
    for b in data["bills"]:
        if b["id"] == ref_l:
            return b
    hits = [b for b in data["bills"] if b["name"].lower() == ref_l]
    if not hits:
        hits = [b for b in data["bills"] if ref_l in b["name"].lower() or b["id"].startswith(ref_l)]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise BillsError(f"no bill matches {ref!r}. Run: dagztagz-bills list --all")
    raise BillsError(f"{ref!r} matches several bills: {', '.join(b['id'] for b in hits)}")


def new_bill(
    data: dict[str, Any],
    *,
    name: str,
    amount: Any,
    rule: dict[str, Any],
    category: str,
    autopay: bool,
    notes: str,
    start: date,
    due_unconfirmed: bool,
    active: bool = True,
) -> dict[str, Any]:
    raw = {
        "id": unique_id(data, name),
        "name": name,
        "amount": str(amount),
        "due": rule,
        "start": start.isoformat(),
        "category": category,
        "autopay": autopay,
        "active": active,
        "due_unconfirmed": due_unconfirmed,
        "notes": notes,
        "payments": [],
    }
    # Run the same validation a loaded file gets, so the CLI cannot write a
    # record that the loader would then refuse.
    return normalize({"bills": [raw]})["bills"][0]
