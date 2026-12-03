"""Command-line interface for dagztagz-bills."""

from __future__ import annotations

import argparse
import copy
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from . import __version__
from .core import (
    CATEGORIES,
    MAX_NOTE,
    BillsError,
    Occurrence,
    all_occurrences,
    bill_amount,
    bill_start,
    current_from,
    due_dates,
    earliest_unsettled,
    empty_data,
    file_digest,
    find_bill,
    default_path,
    is_done,
    load_with_digest,
    locked,
    make_private_dirs,
    money,
    never_due,
    new_bill,
    normalize,
    occurrences,
    parse_date,
    parse_money,
    parse_rule,
    rule_text,
    save,
    atomic_write,
    schedule,
    text_field,
    utc_stamp,
)
from .export import bills_csv, payments_csv, to_ics, upcoming_csv
from .guards import COURT_REMINDER, NOTICE

MAX_DAYS = 36500  # 100 years
BACKDATE_DAYS = 31

EPILOG = (
    NOTICE + "\n\nData file: --file, else $DAGZTAGZ_BILLS_FILE, else "
    "~/.local/share/dagztagz-bills/bills.json. Nothing leaves your machine."
)


# --------------------------------------------------------------------- helpers


def out(text: str = "") -> None:
    print(text)


def footer(args: argparse.Namespace) -> None:
    if not getattr(args, "no_notice", False):
        out()
        out(f"Notice: {NOTICE}")


def today_of(args: argparse.Namespace) -> date:
    t = getattr(args, "today", None)
    return parse_date(t, "--today") if t else date.today()


def data_path(args: argparse.Namespace) -> Path:
    f = getattr(args, "file", None)
    return Path(f).expanduser() if f else default_path()


def warn_if_readable(path: Path) -> None:
    try:
        mode = os.stat(path).st_mode & 0o777
    except OSError:
        return
    if mode & 0o077:
        print(
            f"warning: {path} is readable by other users (mode {mode:o}). Run: chmod 600 {path}",
            file=sys.stderr,
        )


def read(args: argparse.Namespace) -> tuple[Path, dict[str, Any], str]:
    """Load the data file. Returns the path, the data, and a digest of what was read."""
    path = data_path(args)
    data, digest = load_with_digest(path)
    warn_if_readable(path)
    return path, data, digest


def require_unchanged(path: Path, digest: str) -> None:
    """Call with the lock held. Refuse if the file differs from what was confirmed."""
    if file_digest(path) != digest:
        raise BillsError(
            "the data file changed while waiting for your answer. Nothing was changed. "
            "Run the command again."
        )


def confirm(summary: list[str], args: argparse.Namespace) -> bool:
    """Show a summary and require a typed YES, or --yes. Anything else aborts."""
    out("About to change your data file:")
    for line in summary:
        out(f"  {line}")
    if getattr(args, "yes", False):
        out("--yes given, continuing.")
        return True
    try:
        answer = input("Type YES to continue: ")
    except EOFError:
        answer = ""
    if answer.strip() != "YES":
        out("Aborted. Nothing was changed.")
        return False
    return True


def days_label(due: date, today: date, autopay: bool = False) -> str:
    n = (due - today).days
    if n < 0:
        return f"AUTOPAY? {-n}d past" if autopay else f"OVERDUE {-n}d"
    if n == 0:
        return "today"
    return "1 day" if n == 1 else f"{n} days"


def ref_bill(data: dict[str, Any], ref: str, exact: bool = False) -> dict[str, Any]:
    return find_bill(data, ref, exact)


def table(rows: list[list[str]], header: list[str]) -> None:
    widths = [max(len(str(r[i])) for r in [header] + rows) for i in range(len(header))]
    out("  ".join(h.ljust(w) for h, w in zip(header, widths)).rstrip())
    for r in rows:
        out("  ".join(str(c).ljust(w) for c, w in zip(r, widths)).rstrip())


def occ_row(o: Occurrence, today: date) -> list[str]:
    mark = "?" if o.bill["due_unconfirmed"] else ""
    amt = money(o.remaining) if not o.paid else f"{money(o.remaining)} of {money(o.amount)}"
    return [
        o.due.isoformat() + mark,
        days_label(o.due, today, o.bill["autopay"]),
        o.bill["name"],
        o.bill["category"],
        amt,
        "autopay" if o.bill["autopay"] else "",
    ]


UP_HEADER = ["Due", "Left", "Bill", "Category", "Amount", "Autopay"]


def is_pending_autopay(o: Occurrence, today: date) -> bool:
    return o.due < today and o.bill["autopay"]


def occ_footers(occs: list[Occurrence], today: date) -> None:
    if any(o.bill["due_unconfirmed"] for o in occs):
        out("? = the due date is a placeholder. Confirm it with the bill or the payee.")
    if any(is_pending_autopay(o, today) for o in occs):
        out("AUTOPAY? = the date passed and no payment is logged. If the bank took it, "
            "record it with pay. If not, treat it as overdue.")
    if any(o.bill["category"] == "court/legal" for o in occs):
        out(COURT_REMINDER)


def bounded_days(args: argparse.Namespace) -> int:
    if args.days < 0 or args.days > MAX_DAYS:
        raise BillsError(f"--days must be between 0 and {MAX_DAYS}")
    return args.days


def write_private_file(path: Path, text: str, force: bool) -> None:
    """Write an export. New files are created exclusively and never follow a symlink.

    With --force the file is replaced by renaming a private temp file over it, so
    a symlink at the path is replaced, not followed, and a failure leaves the old
    file in place.
    """
    make_private_dirs(path.parent)
    if force:
        atomic_write(path, text)
        return
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    try:
        fd = os.open(path, flags, 0o600)
    except FileExistsError:
        raise BillsError(f"{path} exists. Use --force to overwrite.") from None
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
    except BaseException:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise


# -------------------------------------------------------------------- commands


def cmd_notice(args: argparse.Namespace) -> int:
    out(NOTICE)
    out()
    out("It does not give credit, debt settlement, or debt-relief guidance, and it makes "
        "no claim about credit scores.")
    out("It does not store account numbers, card numbers, or Social Security numbers, "
        "and it refuses text that looks like one.")
    out("It makes no network calls and sends no telemetry.")
    out(COURT_REMINDER)
    out("See RESPONSIBLE_USE.md and SECURITY.md. Contact: dagztagz369@proton.me")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    path = data_path(args)
    with locked(path):
        if path.exists():
            raise BillsError(f"{path} already exists. Nothing was changed.")
        save(path, empty_data())
    out(f"Created {path} (file mode 0600).")
    out("Keep this file private. It is not part of any repository.")
    out("Next: dagztagz-bills add --name Rent --amount 1000 --due monthly:1 --category housing")
    footer(args)
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    path = data_path(args)
    load_with_digest(path)  # fail early, before a lock file or directory is created
    rule = parse_rule(args.due)
    if args.category not in CATEGORIES:
        raise BillsError(f"category must be one of {', '.join(CATEGORIES)}")
    start = parse_date(args.start, "--start") if args.start else today_of(args)
    with locked(path):
        data, _ = load_with_digest(path)
        bill = new_bill(
            data,
            name=args.name,
            amount=parse_money(args.amount),
            rule=rule,
            category=args.category,
            autopay=args.autopay,
            notes=args.notes or "",
            start=start,
            due_unconfirmed=args.unconfirmed,
            active=not args.inactive,
        )
        data["bills"].append(bill)
        save(path, data)
    warn_if_readable(path)
    out(f"Added {bill['name']} (id {bill['id']}): {money(bill_amount(bill))}, "
        f"{rule_text(rule)}, tracking from {bill['start']}.")
    if bill["category"] == "court/legal":
        out(COURT_REMINDER)
    if bill["due_unconfirmed"]:
        out("The due date is marked unconfirmed. It shows with a ? until you run edit --confirmed.")
    if never_due(bill):
        out("Warning: this bill has no due date on or after its start date, so it will never show up.")
    return 0


def status_flags(b: dict[str, Any]) -> list[str]:
    flags = []
    if b["autopay"]:
        flags.append("autopay")
    if not b["active"]:
        flags.append("inactive")
    if b["due_unconfirmed"]:
        flags.append("date?")
    if is_done(b):
        flags.append("done")
    elif b["active"] and never_due(b):
        flags.append("never due")
    return flags


def cmd_list(args: argparse.Namespace) -> int:
    _, data, _ = read(args)
    rows = []
    for b in data["bills"]:
        if not b["active"] and not args.all:
            continue
        rows.append([b["id"], b["name"], b["category"], money(bill_amount(b)),
                     rule_text(b["due"]), ", ".join(status_flags(b))])
    if not rows:
        out("No bills. Add one with: dagztagz-bills add --help")
    else:
        table(rows, ["Id", "Name", "Category", "Amount", "Due rule", "Flags"])
    footer(args)
    return 0


def split_overdue(occs: list[Occurrence], today: date) -> tuple[list[Occurrence], list[Occurrence]]:
    overdue = [o for o in occs if o.due < today and not o.bill["autopay"]]
    pending = [o for o in occs if is_pending_autopay(o, today)]
    return overdue, pending


def cmd_upcoming(args: argparse.Namespace) -> int:
    days = bounded_days(args)
    _, data, _ = read(args)
    today = today_of(args)
    occs = all_occurrences(data, today, today + timedelta(days=days))
    out(f"As of {today.isoformat()}. Overdue items, then everything due in the next {days} days.")
    out()
    if not occs:
        out("Nothing due.")
    else:
        table([occ_row(o, today) for o in occs], UP_HEADER)
        total = sum((o.remaining for o in occs), Decimal("0.00"))
        overdue, pending = split_overdue(occs, today)
        out()
        out(f"Total still to pay: {money(total)} across {len(occs)} item(s).")
        if overdue:
            od = sum((o.remaining for o in overdue), Decimal("0.00"))
            out(f"Overdue: {money(od)} across {len(overdue)} item(s).")
        if pending:
            pd = sum((o.remaining for o in pending), Decimal("0.00"))
            out(f"Autopay items past their date, not confirmed paid: {money(pd)} across {len(pending)} item(s).")
        occ_footers(occs, today)
    footer(args)
    return 0


def cmd_pay(args: argparse.Namespace) -> int:
    path, data, digest = read(args)
    today = today_of(args)
    bill = ref_bill(data, args.bill)
    if not bill["active"]:
        raise BillsError(f"{bill['name']} is inactive. Run: dagztagz-bills edit {bill['id']} --active")
    if args.for_date:
        target_date = parse_date(args.for_date, "--for")
        match = [o for o in occurrences(bill, target_date, target_date) if o.due == target_date]
        if not match:
            valid = ", ".join(str(d) for d in due_dates(
                bill, max(today - timedelta(days=60), bill_start(bill)), today + timedelta(days=60))[:4])
            raise BillsError(f"{bill['name']} has no due date {target_date} that is open for payment. Nearby due dates: {valid or 'none'}")
        occ = match[0]
    else:
        found = earliest_unsettled(bill, today)
        if found is None:
            raise BillsError(f"{bill['name']} has nothing left to pay.")
        occ = found
    if occ.settled and not args.overpay:
        raise BillsError(
            f"{bill['name']} is paid in full for the due date {occ.due}. To record an extra "
            "amount on it anyway, use --amount N --overpay."
        )
    if occ.settled and not args.amount:
        raise BillsError("--overpay needs --amount, because nothing is owed on that due date")
    amount = parse_money(args.amount) if args.amount else occ.remaining
    if amount > occ.remaining and not args.overpay:
        raise BillsError(
            f"{money(amount)} is more than the {money(occ.remaining)} still owed on {occ.due}. "
            f"Pay the rest with --amount {occ.remaining}, pay the next due date with --for DATE, "
            "or use --overpay to record the extra as a credit on this date."
        )
    paid_on = parse_date(args.date, "--date") if args.date else today
    if paid_on > today:
        raise BillsError("--date is in the future. Log a payment only after it is made.")
    note = text_field("note", args.note, MAX_NOTE)
    summary = [
        f"Record a payment on {bill['name']} ({bill['id']})",
        f"Amount: {money(amount)}, paid on {paid_on.isoformat()}",
        f"Applied to the bill due {occ.due.isoformat()} ({money(occ.amount)}, "
        f"{money(occ.paid)} already paid)",
    ]
    left = occ.remaining - amount
    if left > 0:
        summary.append(f"Partial payment: {money(left)} would still be owed on that date.")
    elif left < 0:
        summary.append(f"Overpayment: {money(-left)} more than is owed on that date. It is recorded "
                       "as a credit on this due date only, not applied to the next one.")
    if (today - paid_on).days > BACKDATE_DAYS:
        summary.append(f"Backdated: the payment date is {(today - paid_on).days} days ago. "
                       "The log also records today as the date it was entered.")
    if occ.due > today:
        summary.append("This is a pre-payment of a future due date.")
    if not confirm(summary, args):
        return 1
    with locked(path):
        require_unchanged(path, digest)
        bill["payments"].append(
            {"date": paid_on.isoformat(), "amount": str(amount), "for": occ.due.isoformat(),
             "note": note, "logged_at": utc_stamp()}
        )
        save(path, data)
    out(f"Recorded {money(amount)} for {bill['name']} due {occ.due.isoformat()}.")
    out("This tool is your own record. It does not move money or tell anyone.")
    return 0


def cmd_unpay(args: argparse.Namespace) -> int:
    path, data, digest = read(args)
    bill = ref_bill(data, args.bill, exact=True)
    if not bill["payments"]:
        raise BillsError(f"{bill['name']} has no payments logged.")
    last = bill["payments"][-1]
    summary = [
        f"Delete the last logged payment on {bill['name']} ({bill['id']})",
        f"{money(parse_money(last['amount']))} paid {last['date']}, applied to due {last['for']}",
    ]
    if not confirm(summary, args):
        return 1
    with locked(path):
        require_unchanged(path, digest)
        bill["payments"].pop()
        save(path, data)
    out("Deleted the last payment.")
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    _, data, _ = read(args)
    bills = [ref_bill(data, args.bill)] if args.bill else data["bills"]
    rows = []
    for b in bills:
        for p in b["payments"]:
            rows.append([p["date"], b["name"], money(parse_money(p["amount"])), p["for"], p["note"]])
    rows.sort(key=lambda r: (r[0], r[1]))
    if not rows:
        out("No payments logged.")
    else:
        table(rows, ["Paid", "Bill", "Amount", "For due date", "Note"])
        total = sum((parse_money(b_p["amount"]) for b in bills for b_p in b["payments"]), Decimal("0.00"))
        out()
        out(f"Total logged: {money(total)} in {len(rows)} payment(s).")
    footer(args)
    return 0


def cmd_monthly(args: argparse.Namespace) -> int:
    _, data, _ = read(args)
    today = today_of(args)
    if args.month:
        try:
            y, m = (int(x) for x in args.month.split("-"))
            first = date(y, m, 1)
        except ValueError:
            raise BillsError("--month must look like 2026-12") from None
    else:
        first = today.replace(day=1)
    last = (first.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    rows, scheduled, paid, court = [], Decimal("0.00"), Decimal("0.00"), False
    for b in data["bills"]:
        if not b["active"]:
            continue
        for o in occurrences(b, first, last):
            scheduled += o.amount
            paid += min(o.paid, o.amount)
            court = court or b["category"] == "court/legal"
            state = "paid" if o.settled else (f"{money(o.remaining)} left" if o.paid else "unpaid")
            rows.append([o.due.isoformat() + ("?" if b["due_unconfirmed"] else ""), b["name"],
                         money(o.amount), state, "autopay" if b["autopay"] else ""])
    rows.sort()
    out(f"Month {first:%Y-%m} (active bills, from each bill's tracking start date)")
    out()
    if rows:
        table(rows, ["Due", "Bill", "Amount", "Status", "Autopay"])
    else:
        out("No bills fall in this month.")
    out()
    out(f"Scheduled: {money(scheduled)}   Paid: {money(paid)}   Remaining: {money(scheduled - paid)}")
    if court:
        out(COURT_REMINDER)
    footer(args)
    return 0


def cmd_need(args: argparse.Namespace) -> int:
    _, data, _ = read(args)
    today = today_of(args)
    payday = parse_date(args.payday, "--payday")
    if payday <= today:
        raise BillsError("--payday must be after today")
    last = payday if args.include_payday else payday - timedelta(days=1)
    occs = all_occurrences(data, today, last)
    out(f"Cash needed from {today.isoformat()} until payday {payday.isoformat()} "
        f"({'including' if args.include_payday else 'not including'} bills due on payday).")
    out()
    if not occs:
        out("Nothing due in that window.")
    else:
        table([occ_row(o, today) for o in occs], UP_HEADER)
        total = sum((o.remaining for o in occs), Decimal("0.00"))
        auto = sum((o.remaining for o in occs if o.bill["autopay"]), Decimal("0.00"))
        out()
        out(f"Total needed: {money(total)}")
        out(f"  Autopay (leaves your account on its own): {money(auto)}")
        out(f"  You pay by hand: {money(total - auto)}")
        if any(o.due < today for o in occs):
            out("Past-due items are included, autopay ones too, until you log a payment.")
        occ_footers(occs, today)
    footer(args)
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    days = bounded_days(args)
    _, data, _ = read(args)
    today = today_of(args)
    if args.format == "ics":
        occs = all_occurrences(data, today, today + timedelta(days=days), include_overdue=False)
        text = to_ics(occs)
        what = f"{len(occs)} calendar event(s)"
    elif args.what == "bills":
        text, what = bills_csv(data), "bills"
    elif args.what == "payments":
        text, what = payments_csv(data), "payment log"
    else:
        occs = all_occurrences(data, today, today + timedelta(days=days))
        text, what = upcoming_csv(occs, today), "upcoming items"
    if args.out == "-":
        sys.stdout.write(text)
        return 0
    path = Path(args.out).expanduser()
    write_private_file(path, text, args.force)
    out(f"Wrote {what} to {path} (file mode 0600).")
    if args.format == "ics":
        out("Calendar files contain bill names, amounts, and notes. Share them only with "
            "people you trust. Importing one into a cloud calendar copies that data there.")
    return 0


def _value_text(key: str, value: Any) -> str:
    if key == "due":
        return rule_text(value)
    return str(value)


def cmd_edit(args: argparse.Namespace) -> int:
    path, data, digest = read(args)
    today = today_of(args)
    bill = ref_bill(data, args.bill)
    new = copy.deepcopy(bill)
    notes: list[str] = []

    # Schedule fields (amount, due). Past due dates keep the rule they had.
    if args.amount is not None or args.due is not None:
        amount = str(parse_money(args.amount)) if args.amount is not None else bill["amount"]
        due = parse_rule(args.due) if args.due is not None else bill["due"]
        eff = parse_date(args.effective, "--effective") if args.effective else None
        cur = current_from(bill)
        if not bill["payments"] and not bill["revisions"] and (eff is None or eff <= cur):
            notes.append("No payments are logged yet, so the schedule is corrected from its start date.")
        else:
            eff = eff or today
            if eff <= cur:
                raise BillsError(
                    f"--effective {eff} must be after the date the current schedule began ({cur}). "
                    "Earlier due dates keep their old amount and rule so logged payments stay attached."
                )
            new["revisions"].append({"from": cur.isoformat(), "until": eff.isoformat(),
                                     "amount": bill["amount"], "due": bill["due"]})
            notes.append(f"From {eff} on, the new amount and rule apply. Due dates before {eff} "
                         "keep the old ones and their payments.")
        new["amount"], new["due"] = amount, due
    elif args.effective:
        raise BillsError("--effective only goes with --amount or --due")

    if args.start is not None:
        ns = parse_date(args.start, "--start")
        if bill["payments"]:
            first_paid = min(parse_date(p["for"]) for p in bill["payments"])
            if ns > first_paid:
                raise BillsError(
                    f"--start {ns} is after a logged payment (for {first_paid}). That would hide it. "
                    "Keep an earlier start, or delete the payment with unpay first."
                )
        if bill["revisions"]:
            if ns >= parse_date(bill["revisions"][0]["until"]):
                raise BillsError("--start must be before the first schedule change")
            new["revisions"][0]["from"] = ns.isoformat()
        new["start"] = ns.isoformat()

    for key in ("category", "notes"):
        v = getattr(args, key)
        if v is not None:
            new[key] = v
    for key in ("autopay", "due_unconfirmed"):
        v = getattr(args, key)
        if v is not None:
            new[key] = v

    if args.active is not None:
        if args.active and not bill["active"]:
            since = parse_date(bill["inactive_since"])
            new["active"] = True
            new.pop("inactive_since", None)
            if since < today:
                new["pauses"].append({"from": since.isoformat(), "until": today.isoformat()})
                notes.append(f"Due dates from {since} up to today are skipped as paused, unless a "
                             "payment was logged for them.")
        elif not args.active and bill["active"]:
            new["active"] = False
            new["inactive_since"] = today.isoformat()
            notes.append("The bill leaves every report and export until it is made active again.")

    validated = normalize({"bills": [new]})["bills"][0]
    if validated == bill:
        raise BillsError("nothing to change. See: dagztagz-bills edit --help")
    if validated["start"] < bill["start"]:
        added = [o for o in occurrences(validated, parse_date(validated["start"]),
                                        parse_date(bill["start"]) - timedelta(days=1)) if not o.settled]
        notes.append(f"Moving the start earlier adds {len(added)} unpaid due date(s) before "
                     f"{bill['start']}. They will show as overdue.")
    summary = [f"Edit {bill['name']} ({bill['id']})"]
    for k in ("amount", "due", "start", "category", "notes", "autopay", "active", "due_unconfirmed"):
        if validated[k] != bill[k]:
            summary.append(f"{k}: {_value_text(k, bill[k])} -> {_value_text(k, validated[k])}")
    summary += notes
    if not confirm(summary, args):
        return 1
    with locked(path):
        require_unchanged(path, digest)
        data["bills"][data["bills"].index(bill)] = validated
        save(path, data)
    out(f"Updated {bill['name']}.")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    path, data, digest = read(args)
    bill = ref_bill(data, args.bill, exact=True)
    summary = [
        f"DELETE {bill['name']} ({bill['id']}), {money(bill_amount(bill))}, {rule_text(bill['due'])}",
        f"Its {len(bill['payments'])} logged payment(s) are deleted with it. This cannot be undone.",
        "Tip: edit --no-active keeps the history instead.",
    ]
    if not confirm(summary, args):
        return 1
    with locked(path):
        require_unchanged(path, digest)
        data["bills"].remove(bill)
        save(path, data)
    out(f"Deleted {bill['name']}.")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    path = data_path(args)
    data, _ = load_with_digest(path)  # runs the full validation and the digit filter
    st = path.stat()
    out(f"{path}: {len(data['bills'])} bill(s), schema OK, every payment matches a due date, "
        "no text that looks like an account number or SSN.")
    if st.st_mode & 0o077:
        out(f"Warning: the file mode is {st.st_mode & 0o777:o}. Others on this machine may read it. "
            f"Run: chmod 600 {path}")
    for b in data["bills"]:
        if b["due_unconfirmed"] and b["active"]:
            out(f"Unconfirmed due date: {b['name']}")
        if b["active"] and not is_done(b) and never_due(b):
            out(f"Never due: {b['name']} has no due date on or after its start date.")
    return 0


# ---------------------------------------------------------------------- parser


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--file", default=argparse.SUPPRESS, help="data file (.json, or .yaml with PyYAML)")
    common.add_argument("--today", default=argparse.SUPPRESS, help="treat this YYYY-MM-DD as today (for testing)")
    common.add_argument("--no-notice", action="store_true", default=argparse.SUPPRESS, help="hide the one-line notice")

    gate = argparse.ArgumentParser(add_help=False)
    gate.add_argument("--yes", action="store_true", help="skip the typed YES prompt")

    p = argparse.ArgumentParser(
        prog="dagztagz-bills",
        description="Unofficial DagzTagz organizer for bills and deadlines. Local only. "
        "Not an xAI, SpaceXAI, or Grok product.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[common],
    )
    p.add_argument("--version", action="version", version=f"dagztagz-bills {__version__}")
    sub = p.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def add(name: str, help: str, *parents: argparse.ArgumentParser) -> argparse.ArgumentParser:
        return sub.add_parser(name, help=help, parents=[common, *parents], epilog=EPILOG,
                              formatter_class=argparse.RawDescriptionHelpFormatter)

    add("notice", "print the full notice and limits").set_defaults(func=cmd_notice)
    add("init", "create an empty data file").set_defaults(func=cmd_init)

    s = add("add", "add a bill")
    s.add_argument("--name", required=True)
    s.add_argument("--amount", required=True, help="for example 1000 or 1000.00")
    s.add_argument("--due", required=True, help="monthly:15, once:2027-01-01, or yearly:12-12")
    s.add_argument("--category", default="other", choices=CATEGORIES)
    s.add_argument("--autopay", action="store_true")
    s.add_argument("--start", help="first date to track (YYYY-MM-DD). Default: today")
    s.add_argument("--notes", help="free text. Do not put account numbers here")
    s.add_argument("--unconfirmed", action="store_true", help="the due date is a guess")
    s.add_argument("--inactive", action="store_true", help="track it but leave it out of reports")
    s.set_defaults(func=cmd_add)

    s = add("list", "list bills")
    s.add_argument("--all", action="store_true", help="include inactive bills")
    s.set_defaults(func=cmd_list)

    s = add("upcoming", "overdue items and what is due soon")
    s.add_argument("--days", type=int, default=30, help="default 30, at most 36500")
    s.set_defaults(func=cmd_upcoming)

    s = add("pay", "record a payment (asks for YES)", gate)
    s.add_argument("bill", help="bill id or name")
    s.add_argument("--amount", help="default: what is left on the due date")
    s.add_argument("--date", help="date paid, YYYY-MM-DD. Default: today")
    s.add_argument("--for", dest="for_date", help="due date this payment applies to")
    s.add_argument("--note", help="free text. Do not put account numbers here")
    s.add_argument("--overpay", action="store_true",
                   help="allow more than is owed, or a payment on a due date already paid in full")
    s.set_defaults(func=cmd_pay)

    s = add("unpay", "delete the last logged payment of a bill (asks for YES)", gate)
    s.add_argument("bill")
    s.set_defaults(func=cmd_unpay)

    s = add("history", "show the payment log")
    s.add_argument("bill", nargs="?")
    s.set_defaults(func=cmd_history)

    s = add("monthly", "monthly total, paid so far, and remaining")
    s.add_argument("--month", help="YYYY-MM. Default: this month")
    s.set_defaults(func=cmd_monthly)

    s = add("need", "cash needed before your next payday")
    s.add_argument("--payday", required=True, help="YYYY-MM-DD of your next payday")
    s.add_argument("--include-payday", action="store_true", help="count bills due on payday too")
    s.set_defaults(func=cmd_need)

    s = add("export", "write a calendar (.ics) or spreadsheet (.csv) file")
    s.add_argument("--format", choices=("ics", "csv"), required=True)
    s.add_argument("--what", choices=("bills", "payments", "upcoming"), default="upcoming",
                   help="for csv only. Default: upcoming")
    s.add_argument("--days", type=int, default=365, help="how far ahead. Default 365, at most 36500")
    s.add_argument("--out", required=True, help="output path, or - for stdout")
    s.add_argument("--force", action="store_true", help="overwrite an existing file")
    s.set_defaults(func=cmd_export)

    s = add("edit", "change a bill (asks for YES)", gate)
    s.add_argument("bill")
    s.add_argument("--amount")
    s.add_argument("--due")
    s.add_argument("--effective", help="date a new --amount or --due starts to apply (YYYY-MM-DD). "
                   "Default: today. Earlier due dates keep the old ones")
    s.add_argument("--category", choices=CATEGORIES)
    s.add_argument("--notes")
    s.add_argument("--start")
    s.add_argument("--autopay", action=argparse.BooleanOptionalAction, default=None)
    s.add_argument("--active", action=argparse.BooleanOptionalAction, default=None)
    s.add_argument("--confirmed", dest="due_unconfirmed", action="store_false", default=None,
                   help="the due date is now confirmed")
    s.add_argument("--unconfirmed", dest="due_unconfirmed", action="store_true", default=None)
    s.set_defaults(func=cmd_edit)

    s = add("remove", "delete a bill and its history (asks for YES)", gate)
    s.add_argument("bill")
    s.set_defaults(func=cmd_remove)

    add("check", "validate the data file").set_defaults(func=cmd_check)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except BillsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print()
        out("Aborted. Nothing was changed.")
        return 130
    except (OverflowError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 0
