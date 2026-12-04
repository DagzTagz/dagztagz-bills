"""Data model, due-date math, and storage. Standard library only."""

from __future__ import annotations

import calendar
import hashlib
import json
import os
import re
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterator

from .guards import SensitiveDataError, check_text as _check_text, has_control_characters

SCHEMA = "dagztagz-bills/v1"
CATEGORIES = ("housing", "loan", "tax", "insurance", "court/legal", "utility", "other")
MAX_OCCURRENCES = 2000  # more due dates than this for one bill is an error
MAX_BYTES = 5 * 1024 * 1024  # data files larger than this are refused
MAX_AMOUNT = Decimal("999999999.99")
MAX_NAME, MAX_NOTES, MAX_NOTE = 100, 500, 200
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_LOGGED_AT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


class BillsError(Exception):
    """A user-facing error. The CLI prints it and exits 1."""


def check_text(label: str, text: Any) -> None:
    try:
        _check_text(label, None if text is None else str(text))
    except SensitiveDataError as exc:
        raise BillsError(str(exc)) from None


# ---------------------------------------------------------------- money, dates


def text_field(label: str, value: Any, max_len: int, required: bool = False) -> str:
    """A free-text field: a string, no control characters, short, no sensitive numbers."""
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise BillsError(f"{label}: must be text")
    if has_control_characters(value):
        raise BillsError(f"{label}: contains a control character (newline, escape, or similar)")
    value = value.strip()
    if required and not value:
        raise BillsError(f"{label}: is required")
    if len(value) > max_len:
        raise BillsError(f"{label}: longer than {max_len} characters")
    check_text(label, value)
    return value


def flag(label: str, value: Any, default: bool) -> bool:
    if value is None:
        return default
    if not isinstance(value, bool):
        raise BillsError(f"{label}: must be true or false (a bare true/false, not text)")
    return value


def parse_money(value: Any, label: str = "amount") -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise BillsError(f"{label}: must be a number")
    text = str(value).strip().replace("$", "").replace(",", "")
    try:
        d = Decimal(text)
    except InvalidOperation:
        raise BillsError(f"{label}: not a number: {value!r}") from None
    if not d.is_finite():
        raise BillsError(f"{label}: not a number: {value!r}")
    if d <= 0:
        raise BillsError(f"{label}: must be greater than zero")
    if d > MAX_AMOUNT:
        raise BillsError(f"{label}: larger than {money(MAX_AMOUNT)}")
    try:
        return d.quantize(Decimal("0.01"))
    except InvalidOperation:
        raise BillsError(f"{label}: not a usable amount: {value!r}") from None


def money(d: Decimal) -> str:
    return f"${d:,.2f}"


def parse_date(value: Any, label: str = "date") -> date:
    if value is None:
        raise BillsError(f"{label}: is required (YYYY-MM-DD)")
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


@dataclass
class Segment:
    """One stretch of a bill's schedule: a rule and amount that applied from..until."""

    start: date
    until: date | None  # exclusive; None means "until further notice"
    amount: Decimal
    rule: dict[str, Any]


def bill_amount(bill: dict[str, Any]) -> Decimal:
    return parse_money(bill["amount"])


def bill_start(bill: dict[str, Any]) -> date:
    return parse_date(bill["start"], "start")


def segments(bill: dict[str, Any]) -> list[Segment]:
    """Earlier schedule revisions, then the current schedule."""
    out = [
        Segment(parse_date(r["from"]), parse_date(r["until"]), parse_money(r["amount"]), r["due"])
        for r in bill.get("revisions", [])
    ]
    cur_from = out[-1].until if out else bill_start(bill)
    out.append(Segment(cur_from, None, bill_amount(bill), bill["due"]))  # type: ignore[arg-type]
    return out


def current_from(bill: dict[str, Any]) -> date:
    return segments(bill)[-1].start


def rule_matches(rule: dict[str, Any], d: date) -> bool:
    t = rule["type"]
    if t == "once":
        return d == parse_date(rule["date"])
    if t == "monthly":
        return d == _clamp(d.year, d.month, rule["day"])
    return d.month == rule["month"] and d == _clamp(d.year, rule["month"], rule["day"])


def is_due_date(bill: dict[str, Any], d: date) -> bool:
    for seg in segments(bill):
        if d >= seg.start and (seg.until is None or d < seg.until) and rule_matches(seg.rule, d):
            return True
    return False


def _raw_dates(rule: dict[str, Any], first: date) -> Iterator[date]:
    """Yield due dates on or after `first`, in order, with no upper bound."""
    t = rule["type"]
    try:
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
    except (ValueError, OverflowError):
        return  # ran past the last date Python can represent


def schedule(bill: dict[str, Any], first: date, last: date) -> list[tuple[date, Decimal]]:
    """(due date, amount) pairs in [first, last], across all schedule segments.

    More than MAX_OCCURRENCES is an error, not a silent cut-off: a silent cut
    would make the overdue list wrong without saying so.
    """
    out: list[tuple[date, Decimal]] = []
    for seg in segments(bill):
        lo = max(first, seg.start)
        hi = last if seg.until is None else min(last, seg.until - timedelta(days=1))
        if lo > hi:
            continue
        for d in _raw_dates(seg.rule, lo):
            if d > hi:
                break
            out.append((d, seg.amount))
            if len(out) > MAX_OCCURRENCES:
                raise BillsError(
                    f"{bill['name']}: too many due dates between {first} and {last}. "
                    "Check the start date."
                )
    return out


def due_dates(bill: dict[str, Any], first: date, last: date) -> list[date]:
    return [d for d, _ in schedule(bill, first, last)]


def paid_for(bill: dict[str, Any], due: date) -> Decimal:
    iso = due.isoformat()
    total = Decimal("0.00")
    for p in bill.get("payments", []):
        if str(p.get("for")) == iso:
            total += parse_money(p["amount"], "payment amount")
    return total


def in_pause(bill: dict[str, Any], d: date) -> bool:
    for p in bill.get("pauses", []):
        if parse_date(p["from"]) <= d < parse_date(p["until"]):
            return True
    return False


def occurrences(bill: dict[str, Any], first: date, last: date) -> list[Occurrence]:
    """Due dates with what was paid. Unpaid dates inside a pause are skipped."""
    out = []
    for d, amt in schedule(bill, first, last):
        paid = paid_for(bill, d)
        if not paid and in_pause(bill, d):
            continue
        out.append(Occurrence(bill, d, amt, paid))
    return out


def earliest_unsettled(bill: dict[str, Any], today: date) -> Occurrence | None:
    """The oldest occurrence not fully paid, looking up to 400 days ahead."""
    for occ in occurrences(bill, bill_start(bill), today + timedelta(days=400)):
        if not occ.settled:
            return occ
    return None


def is_done(bill: dict[str, Any]) -> bool:
    """A one-time bill whose only due date is fully paid."""
    if bill["due"]["type"] != "once" or bill["revisions"]:
        return False
    d = parse_date(bill["due"]["date"])
    return d >= bill_start(bill) and paid_for(bill, d) >= bill_amount(bill)


def never_due(bill: dict[str, Any]) -> bool:
    """True when the bill has no due date on or after its start date."""
    start = bill_start(bill)
    if schedule(bill, start, start + timedelta(days=800)):
        return False
    # A one-time date further out than the window above still counts as due.
    return not any(
        s.rule["type"] == "once" and parse_date(s.rule["date"]) >= start for s in segments(bill)
    )


def all_occurrences(
    data: dict[str, Any], today: date, horizon: date, include_overdue: bool = True
) -> list[Occurrence]:
    """Unsettled occurrences of active bills: overdue ones, then up to `horizon`."""
    out: list[Occurrence] = []
    for bill in data["bills"]:
        if not bill["active"]:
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


def make_private_dirs(directory: Path) -> None:
    """Create missing directories as 0700. Existing directories are never changed."""
    missing = []
    p = directory
    while not p.exists():
        missing.append(p)
        if p.parent == p:
            break
        p = p.parent
    for d in reversed(missing):
        d.mkdir(mode=0o700)
        os.chmod(d, 0o700)


def _read_bytes(path: Path) -> bytes:
    if not path.is_file():
        raise BillsError(f"no data file at {path}. Run: dagztagz-bills init")
    with path.open("rb") as fh:
        raw = fh.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise BillsError(f"{path} is larger than {MAX_BYTES // (1024 * 1024)} MiB. Refusing to read it.")
    return raw


def file_digest(path: Path) -> str | None:
    """sha256 of the data file, or None if it does not exist."""
    try:
        return hashlib.sha256(_read_bytes(path)).hexdigest()
    except BillsError:
        return None


def _parse_problem(exc: Exception) -> str:
    """A short parse error without echoing any of the file's text."""
    line = getattr(exc, "lineno", None)
    mark = getattr(exc, "problem_mark", None)
    if line is None and mark is not None:
        line = mark.line + 1
    where = f" near line {line}" if line else ""
    return f"{type(exc).__name__}{where}"


def load_with_digest(path: Path) -> tuple[dict[str, Any], str]:
    raw = _read_bytes(path)
    digest = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8")
        if _is_yaml(path):
            parsed = _yaml_module().safe_load(text)
        else:
            parsed = json.loads(text)
    except BillsError:
        raise
    except Exception as exc:  # parse errors differ by library
        raise BillsError(f"could not read {path}: {_parse_problem(exc)}") from None
    return normalize(parsed), digest


def load(path: Path) -> dict[str, Any]:
    return load_with_digest(path)[0]


@contextmanager
def locked(path: Path) -> Iterator[None]:
    """Exclusive advisory lock on a sidecar file, for read-modify-write.

    POSIX only. Where fcntl is missing the lock is skipped. The lock is never
    held while waiting for a typed YES. See `file_digest` for how a stale
    confirmation is caught.
    """
    try:
        import fcntl
    except ImportError:
        yield
        return
    real = Path(os.path.realpath(path))
    make_private_dirs(real.parent)
    lock_path = real.with_name(real.name + ".lock")
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)  # closing releases the lock


def _bool_list(items: Any, label: str) -> list[dict[str, Any]]:
    if items is None:
        return []
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise BillsError(f"{label}: must be a list of mappings")
    return items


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
        name = text_field(f"bill #{i}: name", b.get("name"), MAX_NAME, required=True)
        bid = b.get("id")
        if bid is None:
            bid = slugify(name)
        if not isinstance(bid, str) or not ID_RE.fullmatch(bid):
            raise BillsError(f"{name}: id must be lowercase letters, digits, and hyphens (max 64)")
        if bid in seen:
            raise BillsError(f"duplicate bill id {bid!r}")
        seen.add(bid)
        cat = str(b.get("category", "other")).strip().lower()
        if cat not in CATEGORIES:
            raise BillsError(f"{name}: category must be one of {', '.join(CATEGORIES)}")
        start = parse_date(b.get("start"), f"{name}: start")
        active = flag(f"{name}: active", b.get("active"), True)
        out: dict[str, Any] = {
            "id": bid,
            "name": name,
            "amount": str(parse_money(b.get("amount"), f"{name}: amount")),
            "due": validate_rule(b.get("due")),
            "start": start.isoformat(),
            "category": cat,
            "autopay": flag(f"{name}: autopay", b.get("autopay"), False),
            "active": active,
            "due_unconfirmed": flag(f"{name}: due_unconfirmed", b.get("due_unconfirmed"), False),
            "notes": text_field(f"{name}: notes", b.get("notes"), MAX_NOTES),
            "revisions": [],
            "pauses": [],
            "payments": [],
        }
        if not active:
            since = b.get("inactive_since")
            out["inactive_since"] = parse_date(since, f"{name}: inactive_since").isoformat() if since else start.isoformat()
        # schedule revisions: contiguous segments that end where the next begins
        prev_until = start
        for r in _bool_list(b.get("revisions"), f"{name}: revisions"):
            frm = parse_date(r.get("from"), f"{name}: revision from")
            until = parse_date(r.get("until"), f"{name}: revision until")
            if frm != prev_until or until <= frm:
                raise BillsError(f"{name}: revisions must be in order with no gaps")
            out["revisions"].append(
                {"from": frm.isoformat(), "until": until.isoformat(),
                 "amount": str(parse_money(r.get("amount"), f"{name}: revision amount")),
                 "due": validate_rule(r.get("due"))}
            )
            prev_until = until
        for p in _bool_list(b.get("pauses"), f"{name}: pauses"):
            frm = parse_date(p.get("from"), f"{name}: pause from")
            until = parse_date(p.get("until"), f"{name}: pause until")
            if until <= frm:
                raise BillsError(f"{name}: a pause must end after it starts")
            out["pauses"].append({"from": frm.isoformat(), "until": until.isoformat()})
        for p in _bool_list(b.get("payments"), f"{name}: payments"):
            paid_on = parse_date(p.get("date"), f"{name}: payment date")
            for_date = parse_date(p.get("for"), f"{name}: payment for")
            if not is_due_date(out, for_date):
                raise BillsError(
                    f"{name}: payment applied to {for_date}, which is not a due date of this bill. "
                    "Fix the date in the file, or remove the payment."
                )
            logged = p.get("logged_at") or ""
            if logged and not (isinstance(logged, str) and _LOGGED_AT.fullmatch(logged)):
                raise BillsError(f"{name}: payment logged_at must look like 2026-12-02T15:04:05Z")
            out["payments"].append(
                {
                    "date": paid_on.isoformat(),
                    "amount": str(parse_money(p.get("amount"), f"{name}: payment amount")),
                    "for": for_date.isoformat(),
                    "note": text_field(f"{name}: payment note", p.get("note"), MAX_NOTE),
                    "logged_at": logged,
                }
            )
        bills.append(out)
    return {"schema": SCHEMA, "bills": bills}


def save(path: Path, data: dict[str, Any]) -> None:
    """Write atomically. The file is 0600. A directory this call creates is 0700.

    A symlinked data file is followed: the target is replaced and the link is
    kept, so a link into an encrypted volume keeps pointing there.
    """
    real = Path(os.path.realpath(path))
    make_private_dirs(real.parent)
    if _is_yaml(real):
        text = _yaml_module().safe_dump(data, sort_keys=False, allow_unicode=True)
    else:
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    atomic_write(real, text)


def atomic_write(real: Path, text: str) -> None:
    """Temp file in the same directory (0600), fsync, rename over, fsync the directory."""
    fd, tmp = tempfile.mkstemp(prefix=".bills-", dir=real.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, real)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    try:
        dfd = os.open(real.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass  # some filesystems cannot fsync a directory


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:64].strip("-")
    return s or "bill"


def unique_id(data: dict[str, Any], name: str) -> str:
    base = slugify(name)[:58].strip("-") or "bill"
    ids = {b["id"] for b in data["bills"]}
    cand, n = base, 2
    while cand in ids:
        cand, n = f"{base}-{n}", n + 1
    return cand


def find_bill(data: dict[str, Any], ref: str, exact: bool = False) -> dict[str, Any]:
    """Find a bill by id or name. `exact` turns off partial matching (used by deletes)."""
    ref_l = ref.strip().lower()
    for b in data["bills"]:
        if b["id"] == ref_l:
            return b
    hits = [b for b in data["bills"] if b["name"].lower() == ref_l]
    if not hits and not exact:
        hits = [b for b in data["bills"] if ref_l in b["name"].lower() or b["id"].startswith(ref_l)]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        hint = " Deleting needs the exact id or name." if exact else ""
        raise BillsError(f"no bill matches {ref!r}.{hint} Run: dagztagz-bills list --all")
    raise BillsError(f"{ref!r} matches several bills: {', '.join(b['id'] for b in hits)}")


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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
