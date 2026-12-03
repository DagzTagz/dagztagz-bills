"""Command-line interface for dagztagz-bills."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from . import __version__
from .core import (
    CATEGORIES,
    BillsError,
    check_text,
    Occurrence,
    all_occurrences,
    bill_amount,
    bill_start,
    due_dates,
    earliest_unsettled,
    empty_data,
    find_bill,
    default_path,
    load,
    money,
    new_bill,
    normalize,
    occurrences,
    parse_date,
    parse_money,
    parse_rule,
    rule_text,
    save,
)
from .export import bills_csv, payments_csv, to_ics, upcoming_csv
from .guards import NOTICE

COURT_REMINDER = (
    "Court-ordered payments: confirm the amount, due date, and how to pay with the "
    "court clerk. This tool cannot know what a court requires."
)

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


def days_label(due: date, today: date) -> str:
    n = (due - today).days
    if n < 0:
        return f"OVERDUE {-n}d"
    if n == 0:
        return "today"
    return "1 day" if n == 1 else f"{n} days"


def ref_bill(data: dict[str, Any], ref: str) -> dict[str, Any]:
    return find_bill(data, ref)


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
        days_label(o.due, today),
        o.bill["name"],
        o.bill["category"],
        amt,
        "autopay" if o.bill["autopay"] else "",
    ]


UP_HEADER = ["Due", "Left", "Bill", "Category", "Amount", "Autopay"]


def guard(label: str, text: str | None) -> None:
    check_text(label, text)


def write_private_file(path: Path, text: str, force: bool) -> None:
    if path.exists() and not force:
        raise BillsError(f"{path} exists. Use --force to overwrite.")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    os.chmod(path, 0o600)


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
    data = load(path)
    rule = parse_rule(args.due)
    if args.category not in CATEGORIES:
        raise BillsError(f"category must be one of {', '.join(CATEGORIES)}")
    start = parse_date(args.start, "--start") if args.start else today_of(args)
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
    out(f"Added {bill['name']} (id {bill['id']}): {money(bill_amount(bill))}, "
        f"{rule_text(rule)}, tracking from {bill['start']}.")
    if bill["category"] == "court/legal":
        out(COURT_REMINDER)
    if bill["due_unconfirmed"]:
        out("The due date is marked unconfirmed. It shows with a ? until you run edit --confirmed.")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    data = load(data_path(args))
    rows = []
    for b in data["bills"]:
        if not b.get("active", True) and not args.all:
            continue
        flags = []
        if b["autopay"]:
            flags.append("autopay")
        if not b["active"]:
            flags.append("inactive")
        if b["due_unconfirmed"]:
            flags.append("date?")
        rows.append([b["id"], b["name"], b["category"], money(bill_amount(b)),
                     rule_text(b["due"]), ", ".join(flags)])
    if not rows:
        out("No bills. Add one with: dagztagz-bills add --help")
    else:
        table(rows, ["Id", "Name", "Category", "Amount", "Due rule", "Flags"])
    footer(args)
    return 0


def cmd_upcoming(args: argparse.Namespace) -> int:
    if args.days < 0:
        raise BillsError("--days must be 0 or more")
    data = load(data_path(args))
    today = today_of(args)
    horizon = today + timedelta(days=args.days)
    occs = all_occurrences(data, today, horizon)
    out(f"As of {today.isoformat()}. Overdue items, then everything due in the next {args.days} days.")
    out()
    if not occs:
        out("Nothing due.")
    else:
        table([occ_row(o, today) for o in occs], UP_HEADER)
        total = sum((o.remaining for o in occs), Decimal("0.00"))
        overdue = [o for o in occs if o.due < today]
        out()
        out(f"Total still to pay: {money(total)} across {len(occs)} item(s).")
        if overdue:
            od = sum((o.remaining for o in overdue), Decimal("0.00"))
            out(f"Overdue: {money(od)} across {len(overdue)} item(s).")
        if any(o.bill["due_unconfirmed"] for o in occs):
            out("? = the due date is a placeholder. Confirm it with the bill or the payee.")
        if any(o.bill["category"] == "court/legal" for o in occs):
            out(COURT_REMINDER)
    footer(args)
    return 0


def cmd_pay(args: argparse.Namespace) -> int:
    path = data_path(args)
    data = load(path)
    today = today_of(args)
    bill = ref_bill(data, args.bill)
    if args.for_date:
        target_date = parse_date(args.for_date, "--for")
        match = [o for o in occurrences(bill, target_date, target_date) if o.due == target_date]
        if not match:
            valid = ", ".join(d.isoformat() for d in due_dates(bill, today - timedelta(days=60), today + timedelta(days=60))[:4])
            raise BillsError(f"{bill['name']} has no due date {target_date}. Nearby due dates: {valid or 'none'}")
        occ = match[0]
    else:
        found = earliest_unsettled(bill, today)
        if found is None:
            raise BillsError(f"{bill['name']} has nothing left to pay.")
        occ = found
    amount = parse_money(args.amount) if args.amount else occ.remaining
    paid_on = parse_date(args.date, "--date") if args.date else today
    if paid_on > today:
        raise BillsError("--date is in the future. Log a payment only after it is made.")
    guard("note", args.note)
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
        summary.append(f"Warning: this is {money(-left)} more than is owed on that date. "
                       "The extra is recorded but not carried to the next one.")
    if not confirm(summary, args):
        return 1
    bill["payments"].append(
        {"date": paid_on.isoformat(), "amount": str(amount), "for": occ.due.isoformat(),
         "note": args.note or ""}
    )
    save(path, data)
    out(f"Recorded {money(amount)} for {bill['name']} due {occ.due.isoformat()}.")
    out("This tool is your own record. It does not move money or tell anyone.")
    return 0


def cmd_unpay(args: argparse.Namespace) -> int:
    path = data_path(args)
    data = load(path)
    bill = ref_bill(data, args.bill)
    if not bill["payments"]:
        raise BillsError(f"{bill['name']} has no payments logged.")
    last = bill["payments"][-1]
    summary = [
        f"Delete the last logged payment on {bill['name']} ({bill['id']})",
        f"{money(parse_money(last['amount']))} paid {last['date']}, applied to due {last['for']}",
    ]
    if not confirm(summary, args):
        return 1
    bill["payments"].pop()
    save(path, data)
    out("Deleted the last payment.")
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    data = load(data_path(args))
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
    data = load(data_path(args))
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
    rows, scheduled, paid = [], Decimal("0.00"), Decimal("0.00")
    for b in data["bills"]:
        if not b["active"]:
            continue
        for o in occurrences(b, first, last):
            scheduled += o.amount
            paid += min(o.paid, o.amount)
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
    footer(args)
    return 0


def cmd_need(args: argparse.Namespace) -> int:
    data = load(data_path(args))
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
            out("Overdue items are included.")
        if any(o.bill["due_unconfirmed"] for o in occs):
            out("? = the due date is a placeholder. Confirm it with the bill or the payee.")
    footer(args)
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    data = load(data_path(args))
    today = today_of(args)
    if args.format == "ics":
        occs = all_occurrences(data, today, today + timedelta(days=args.days), include_overdue=False)
        text = to_ics(occs)
        what = f"{len(occs)} calendar event(s)"
    elif args.what == "bills":
        text, what = bills_csv(data), "bills"
    elif args.what == "payments":
        text, what = payments_csv(data), "payment log"
    else:
        occs = all_occurrences(data, today, today + timedelta(days=args.days))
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


def cmd_edit(args: argparse.Namespace) -> int:
    path = data_path(args)
    data = load(path)
    bill = ref_bill(data, args.bill)
    changes: dict[str, Any] = {}
    if args.amount is not None:
        changes["amount"] = str(parse_money(args.amount))
    if args.due is not None:
        changes["due"] = parse_rule(args.due)
    if args.category is not None:
        changes["category"] = args.category
    if args.notes is not None:
        changes["notes"] = args.notes
    if args.start is not None:
        changes["start"] = parse_date(args.start, "--start").isoformat()
    for key in ("autopay", "active", "due_unconfirmed"):
        v = getattr(args, key)
        if v is not None:
            changes[key] = v
    if not changes:
        raise BillsError("nothing to change. See: dagztagz-bills edit --help")
    candidate = dict(bill, **changes)
    normalize({"bills": [candidate]})  # same validation a loaded file gets
    summary = [f"Edit {bill['name']} ({bill['id']})"]
    for k, v in changes.items():
        summary.append(f"{k}: {bill[k]} -> {v}")
    if not confirm(summary, args):
        return 1
    bill.update(changes)
    save(path, data)
    out(f"Updated {bill['name']}.")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    path = data_path(args)
    data = load(path)
    bill = ref_bill(data, args.bill)
    summary = [
        f"DELETE {bill['name']} ({bill['id']}), {money(bill_amount(bill))}, {rule_text(bill['due'])}",
        f"Its {len(bill['payments'])} logged payment(s) are deleted with it. This cannot be undone.",
        "Tip: edit --inactive keeps the history instead.",
    ]
    if not confirm(summary, args):
        return 1
    data["bills"].remove(bill)
    save(path, data)
    out(f"Deleted {bill['name']}.")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    path = data_path(args)
    data = load(path)  # load runs the full validation and the digit filter
    st = path.stat()
    out(f"{path}: {len(data['bills'])} bill(s), schema OK, no text that looks like an "
        "account number or SSN.")
    if st.st_mode & 0o077:
        out(f"Warning: the file mode is {st.st_mode & 0o777:o}. Others on this machine may read it. "
            f"Run: chmod 600 {path}")
    for b in data["bills"]:
        if b["due_unconfirmed"] and b["active"]:
            out(f"Unconfirmed due date: {b['name']}")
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
    s.add_argument("--days", type=int, default=30, help="default 30")
    s.set_defaults(func=cmd_upcoming)

    s = add("pay", "record a payment (asks for YES)", gate)
    s.add_argument("bill", help="bill id or name")
    s.add_argument("--amount", help="default: what is left on the due date")
    s.add_argument("--date", help="date paid, YYYY-MM-DD. Default: today")
    s.add_argument("--for", dest="for_date", help="due date this payment applies to")
    s.add_argument("--note", help="free text. Do not put account numbers here")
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
    s.add_argument("--days", type=int, default=365, help="how far ahead. Default 365")
    s.add_argument("--out", required=True, help="output path, or - for stdout")
    s.add_argument("--force", action="store_true", help="overwrite an existing file")
    s.set_defaults(func=cmd_export)

    s = add("edit", "change a bill (asks for YES)", gate)
    s.add_argument("bill")
    s.add_argument("--amount")
    s.add_argument("--due")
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
    except BrokenPipeError:
        return 0
