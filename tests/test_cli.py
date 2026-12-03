import json
import os
import stat

import pytest

from dagztagz_bills.core import load


def test_upcoming_lists_overdue_first_and_flags(run):
    code, out, _ = run("upcoming", "--days", "45")
    assert code == 0
    lines = out.splitlines()
    first = next(l for l in lines if l.startswith("2026-12-01"))
    assert "OVERDUE 1d" in first and "Rent" in first
    assert "$45.00 of $85.00" in out  # partial payment shown
    assert "2026-12-20?" in out  # unconfirmed marker
    assert "Gym" not in out  # inactive
    assert "Notice:" in out and "not financial, legal, tax, or debt-relief advice" in out
    assert "court clerk" in out
    dates = [l.split()[0].rstrip("?") for l in lines if l[:4] == "2026" or l[:4] == "2027"]
    assert dates == sorted(dates)


def test_upcoming_boundary_inclusive(run):
    _, out, _ = run("upcoming", "--days", "30")
    assert "2027-01-01" in out
    _, out, _ = run("upcoming", "--days", "29")
    assert "2027-01-01" not in out


def test_pay_requires_yes(run, datafile, monkeypatch):
    before = datafile.read_text()
    code, out, _ = run("pay", "rent", stdin="no\n", monkeypatch=monkeypatch)
    assert code == 1 and "Aborted" in out
    assert datafile.read_text() == before
    code, out, _ = run("pay", "rent", stdin="yes\n", monkeypatch=monkeypatch)
    assert code == 1 and datafile.read_text() == before  # lowercase is not YES
    code, out, _ = run("pay", "rent", stdin="", monkeypatch=monkeypatch)
    assert code == 1 and datafile.read_text() == before  # EOF aborts


def test_pay_with_typed_yes_applies_to_overdue_first(run, datafile, monkeypatch):
    code, out, _ = run("pay", "rent", stdin="YES\n", monkeypatch=monkeypatch)
    assert code == 0
    p = load(datafile)["bills"][0]["payments"][0]
    assert p["for"] == "2026-12-01" and p["amount"] == "1000.00" and p["date"] == "2026-12-02"
    _, out, _ = run("upcoming", "--days", "5")
    assert "OVERDUE" not in out


def test_partial_then_rest(run, datafile):
    assert run("pay", "rent", "--amount", "400", "--yes")[0] == 0
    _, out, _ = run("upcoming", "--days", "1")
    assert "$600.00 of $1,000.00" in out
    assert run("pay", "rent", "--amount", "600", "--yes")[0] == 0
    _, out, _ = run("upcoming", "--days", "1")
    assert "Rent" not in out
    _, out, _ = run("history", "rent")
    assert "$400.00" in out and "$600.00" in out and "$1,000.00 in 2 payment" in out


def test_pay_future_date_refused(run, datafile):
    before = datafile.read_text()
    code, _, err = run("pay", "rent", "--date", "2026-12-10", "--yes")
    assert code == 1 and "future" in err and datafile.read_text() == before


def test_pay_for_invalid_due_date(run):
    code, _, err = run("pay", "rent", "--for", "2026-12-07", "--yes")
    assert code == 1 and "no due date" in err


def test_pay_refuses_account_number_in_note(run, datafile):
    before = datafile.read_text()
    code, _, err = run("pay", "rent", "--note", "acct 123456789012", "--yes")
    assert code == 1 and "does not store" in err and datafile.read_text() == before


def test_add_and_refuse_sensitive(run, datafile):
    code, out, _ = run("add", "--name", "Gas", "--amount", "$60", "--due", "monthly:5", "--category", "utility")
    assert code == 0 and "id gas" in out
    code, _, err = run("add", "--name", "Bank", "--amount", "5", "--due", "monthly:5", "--notes", "SSN 123-45-6789")
    assert code == 1 and "Social Security" in err
    code, _, err = run("add", "--name", "Bank 123456789012", "--amount", "5", "--due", "monthly:5")
    assert code == 1
    assert [b["id"] for b in load(datafile)["bills"]].count("gas") == 1


def test_add_court_prints_clerk_reminder(run):
    code, out, _ = run("add", "--name", "Fine", "--amount", "20", "--due", "monthly:3", "--category", "court/legal")
    assert code == 0 and "court clerk" in out


def test_remove_requires_yes_and_unpay(run, datafile, monkeypatch):
    before = datafile.read_text()
    code, out, _ = run("remove", "gym", stdin="n\n", monkeypatch=monkeypatch)
    assert code == 1 and datafile.read_text() == before
    code, out, _ = run("remove", "gym", "--yes")
    assert code == 0 and "gym" not in [b["id"] for b in load(datafile)["bills"]]
    code, _, _ = run("unpay", "electric", stdin="NO\n", monkeypatch=monkeypatch)
    assert code == 1 and len(load(datafile)["bills"][-1]["payments"]) == 1
    assert run("unpay", "electric", "--yes")[0] == 0
    assert load(datafile)["bills"][-1]["payments"] == []


def test_edit_gated_and_confirm_flag(run, datafile, monkeypatch):
    before = datafile.read_text()
    code, out, _ = run("edit", "tax-payment-plan", "--confirmed", "--due", "monthly:18",
                       stdin="no\n", monkeypatch=monkeypatch)
    assert code == 1 and datafile.read_text() == before
    code, out, _ = run("edit", "tax-payment-plan", "--confirmed", "--due", "monthly:18", "--yes")
    assert code == 0
    b = load(datafile)["bills"][3]
    assert b["due"]["day"] == 18 and b["due_unconfirmed"] is False
    code, _, err = run("edit", "rent", "--yes")
    assert code == 1 and "nothing to change" in err


def test_monthly_totals(run):
    _, out, _ = run("monthly")
    assert "Scheduled: $1,385.00   Paid: $40.00   Remaining: $1,345.00" in out
    _, out, _ = run("monthly", "--month", "2027-03")
    assert "Car insurance" in out and "2027-03-20" in out
    code, _, err = run("monthly", "--month", "March")
    assert code == 1 and "--month" in err


def test_need_before_payday(run):
    _, out, _ = run("need", "--payday", "2026-12-20")
    assert "Total needed: $1,150.00" in out  # overdue rent + loan on 12-10; the 12-20 tax item is excluded
    assert "Autopay (leaves your account on its own): $150.00" in out
    assert "You pay by hand: $1,000.00" in out
    _, out, _ = run("need", "--payday", "2026-12-20", "--include-payday")
    assert "Total needed: $1,200.00" in out
    code, _, err = run("need", "--payday", "2026-12-02")
    assert code == 1 and "after today" in err


def test_export_ics(run, tmp_path):
    out_path = tmp_path / "x.ics"
    code, out, _ = run("export", "--format", "ics", "--days", "45", "--out", str(out_path))
    assert code == 0
    assert stat.S_IMODE(out_path.stat().st_mode) == 0o600
    raw = out_path.read_bytes()
    text = raw.decode()
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n")
    assert "\n" not in text.replace("\r\n", "")  # CRLF only
    assert text.count("BEGIN:VEVENT") == text.count("END:VEVENT") == 6  # overdue rent is not a future event
    assert "DTSTART;VALUE=DATE:20261210" in text
    assert "SUMMARY:Student loan due $150.00 (autopay)" in text
    assert "SUMMARY:Electric due $45.00" in text
    assert "UID:rent-2027-01-01@dagztagz-bills.local" in text
    assert "Gym" not in text
    assert all(len(l.encode()) <= 75 for l in text.split("\r\n"))
    code, _, err = run("export", "--format", "ics", "--out", str(out_path))
    assert code == 1 and "--force" in err
    assert run("export", "--format", "ics", "--out", str(out_path), "--force")[0] == 0


def test_export_csv_variants_and_formula_guard(run, tmp_path, datafile):
    assert run("add", "--name", "=HYPERLINK(1)", "--amount", "5", "--due", "monthly:3")[0] == 0
    p = tmp_path / "b.csv"
    assert run("export", "--format", "csv", "--what", "bills", "--out", str(p))[0] == 0
    text = p.read_text()
    assert "'=HYPERLINK(1)" in text and ",=HYPERLINK" not in text
    assert run("export", "--format", "csv", "--what", "payments", "--out", "-")[0] == 0
    code, out, _ = run("export", "--format", "csv", "--what", "upcoming", "--days", "45", "--out", "-")
    assert out.splitlines()[0].startswith("due_date,days_left,bill")


def test_file_mode_and_check(run, tmp_path):
    f = tmp_path / "new" / "mine.json"
    assert run("init", file=f)[0] == 0
    assert stat.S_IMODE(f.stat().st_mode) == 0o600
    assert stat.S_IMODE(f.parent.stat().st_mode) == 0o700
    assert run("init", file=f)[0] == 1  # never overwrites
    assert run("add", "--name", "A", "--amount", "1", "--due", "monthly:1", file=f)[0] == 0
    assert stat.S_IMODE(f.stat().st_mode) == 0o600
    os.chmod(f, 0o644)
    code, out, _ = run("check", file=f)
    assert code == 0 and "chmod 600" in out


def test_check_catches_hand_edited_sensitive_text(run, datafile):
    d = json.loads(datafile.read_text())
    d["bills"][0]["notes"] = "acct 1234567890123"
    datafile.write_text(json.dumps(d))
    code, _, err = run("check")
    assert code == 1 and "does not store" in err


def test_yaml_roundtrip(run, tmp_path):
    pytest.importorskip("yaml")
    f = tmp_path / "b.yaml"
    assert run("init", file=f)[0] == 0
    assert run("add", "--name", "Rent", "--amount", "10", "--due", "monthly:3", file=f)[0] == 0
    assert "name: Rent" in f.read_text()
    code, out, _ = run("upcoming", file=f)
    assert code == 0 and "Rent" in out


def test_example_yaml_matches_json():
    pytest.importorskip("yaml")
    from pathlib import Path
    from dagztagz_bills.core import load
    root = Path(__file__).resolve().parent.parent / "examples"
    assert load(root / "bills.example.yaml") == load(root / "bills.example.json")


def test_missing_file_message(run, tmp_path):
    code, _, err = run("list", file=tmp_path / "nope.json")
    assert code == 1 and "init" in err


def test_notice_command(run):
    code, out, _ = run("notice")
    assert code == 0 and "dagztagz369@proton.me" in out and "clerk" in out


def test_no_network_imports():
    from pathlib import Path
    src = Path(__file__).resolve().parent.parent / "src"
    banned = ("socket", "urllib", "http", "requests", "subprocess", "smtplib", "ftplib")
    for f in src.rglob("*.py"):
        for line in f.read_text().splitlines():
            t = line.strip()
            if t.startswith(("import ", "from ")):
                mod = t.split()[1].split(".")[0]
                assert mod not in banned, f"{f}: {t}"
