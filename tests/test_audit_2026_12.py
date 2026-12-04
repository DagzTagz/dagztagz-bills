"""Regression tests for the December 2026 security and state-machine audits.

Each test is named for the finding it covers (S = security audit, F = state
machine audit). See docs/audits/. All data here is fictional.
"""

from __future__ import annotations

import json
import os
import stat
from datetime import date

import pytest

from dagztagz_bills.core import BillsError, due_dates, load, normalize
from dagztagz_bills.guards import SensitiveDataError, check_text


def bill(**kw):
    base = {"name": "X", "amount": "10", "due": {"type": "monthly", "day": 1},
            "start": "2026-01-01"}
    base.update(kw)
    return normalize({"bills": [base]})["bills"][0]


# ------------------------------------------------------------ security audit


@pytest.mark.parametrize("text", [
    "acct 1234\u00a05678\u00a09012",      # no-break space
    "acct 1234\u200b5678\u200b9012",      # zero-width space
    "acct 1234\u20135678\u20139012",      # en dash
    "acct 1234.5678.9012",
    "acct 1234_5678_9012",
    "acct 1234-56-78",                    # looks like a date, is not one
    "ssn 123.45.6789",
    "ssn 123\u00a045\u00a06789",
    "acct \uff11\uff12\uff13\uff14\uff15\uff16\uff17\uff18\uff19\uff10",  # fullwidth
])
def test_s_guard_bypasses_are_refused(text):
    with pytest.raises(SensitiveDataError):
        check_text("notes", text)


@pytest.mark.parametrize("text", [
    "due 2026-12-12", "paid 12/30/2026", "ends in 4321", "$12.50 and $13.75", "v1.2.3",
    "ref 12.50", "call 555-1234",
])
def test_s_guard_keeps_allowing_ordinary_text(text):
    check_text("notes", text)


def test_s_id_must_be_a_slug():
    with pytest.raises(BillsError, match="id"):
        bill(id="x\r\nBEGIN:VEVENT\r\nSUMMARY:injected")
    with pytest.raises(BillsError, match="id"):
        bill(id="Has Space")


@pytest.mark.parametrize("field", ["name", "notes"])
def test_s_control_characters_rejected(run, field):
    args = ["add", "--name", "Safe", "--amount", "5", "--due", "monthly:9"]
    bad = "bad\x1b[2Jtext"
    args = [a if a != "Safe" else bad for a in args] if field == "name" else args + ["--notes", bad]
    code, _, err = run(*args)
    assert code == 1 and "control character" in err


def test_s_bidi_override_rejected():
    with pytest.raises(BillsError, match="control character"):
        bill(name="evil\u202egnp.exe")


def test_s_csv_numbers_are_not_quoted_but_text_is(run):
    code, out, _ = run("export", "--format", "csv", "--what", "upcoming", "--days", "5", "--out", "-")
    row = next(l for l in out.splitlines() if l.startswith("2026-12-01"))
    assert row.split(",")[1] == "-1"
    code, out, _ = run("add", "--name=-Dash", "--amount", "5", "--due", "monthly:9")
    code, out, _ = run("export", "--format", "csv", "--what", "bills", "--out", "-")
    assert "'-Dash" in out


def test_s_export_refuses_dangling_symlink(run, tmp_path):
    victim = tmp_path / "victim"
    link = tmp_path / "out.ics"
    link.symlink_to(victim)
    code, _, err = run("export", "--format", "ics", "--out", str(link))
    assert code == 1 and not victim.exists()


def test_s_export_force_replaces_symlink_not_target(run, tmp_path):
    target = tmp_path / "precious.txt"
    target.write_text("keep me")
    link = tmp_path / "out.ics"
    link.symlink_to(target)
    code, _, _ = run("export", "--format", "ics", "--out", str(link), "--force")
    assert code == 0
    assert target.read_text() == "keep me"
    assert not link.is_symlink() and stat.S_IMODE(link.stat().st_mode) == 0o600


def test_s_export_creates_private_directories(run, tmp_path):
    old = os.umask(0o022)
    try:
        code, _, _ = run("export", "--format", "ics", "--out", str(tmp_path / "a" / "b" / "x.ics"))
    finally:
        os.umask(old)
    assert code == 0
    assert stat.S_IMODE((tmp_path / "a").stat().st_mode) == 0o700
    assert stat.S_IMODE((tmp_path / "a" / "b").stat().st_mode) == 0o700


def test_s_export_is_atomic_on_force(run, tmp_path, monkeypatch):
    out = tmp_path / "x.ics"
    assert run("export", "--format", "ics", "--out", str(out))[0] == 0
    good = out.read_bytes()
    import dagztagz_bills.cli as cli

    def boom(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(cli, "to_ics", lambda *a, **k: "x" * 10)
    monkeypatch.setattr(os, "fsync", boom)
    code, _, err = run("export", "--format", "ics", "--out", str(out), "--force")
    assert code == 1 and out.read_bytes() == good
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".")] == []


@pytest.mark.parametrize("argv,needle", [
    (["add", "--name", "Big", "--amount", "1e30", "--due", "monthly:9"], "amount"),
    (["add", "--name", "Big", "--amount", "99999999999", "--due", "monthly:9"], "amount"),
    (["upcoming", "--days", "99999999999"], "--days"),
])
def test_s_bad_numbers_exit_cleanly(run, argv, needle):
    code, _, err = run(*argv)
    assert code == 1 and needle in err and "Traceback" not in err


def test_s_date_overflow_exits_cleanly(run):
    code, _, err = run("upcoming", today="9999-12-31")
    assert code == 1 and "Traceback" not in err


def test_s_keyboard_interrupt_at_prompt_changes_nothing(run, datafile, monkeypatch):
    before = datafile.read_text()
    import builtins

    def boom(*a):
        raise KeyboardInterrupt

    monkeypatch.setattr(builtins, "input", boom)
    code, out, _ = run("pay", "rent")
    assert code == 130 and "Nothing was changed" in out and datafile.read_text() == before


def test_s_yaml_alias_to_non_scalar_rejected():
    pytest.importorskip("yaml")
    with pytest.raises(BillsError, match="notes"):
        normalize({"bills": [{"name": "A", "amount": "1", "due": {"type": "monthly", "day": 1},
                              "start": "2026-01-01", "notes": ["x", "y"]}]})
    with pytest.raises(BillsError, match="name"):
        normalize({"bills": [{"name": ["A"], "amount": "1", "due": {"type": "monthly", "day": 1},
                              "start": "2026-01-01"}]})


def test_s_booleans_must_be_booleans():
    for key in ("autopay", "active", "due_unconfirmed"):
        with pytest.raises(BillsError, match=key):
            bill(**{key: "false"})


def test_s_file_size_cap(tmp_path):
    p = tmp_path / "big.json"
    p.write_text('{"bills": [], "pad": "' + "x" * (6 * 1024 * 1024) + '"}')
    with pytest.raises(BillsError, match="larger than"):
        load(p)


def test_s_warns_when_file_is_readable_by_others(run, datafile):
    os.chmod(datafile, 0o644)
    code, _, err = run("list")
    assert code == 0 and "readable by other users" in err and "chmod 600" in err
    os.chmod(datafile, 0o600)
    code, _, err = run("list")
    assert "readable by other users" not in err


def test_s_lost_update_during_confirmation_is_refused(run, datafile, monkeypatch):
    import dagztagz_bills.cli as cli

    real_main = cli.main

    def confirm_after_other_writer(summary, args):
        assert real_main(["--file", str(datafile), "--today", "2026-12-02", "add", "--name", "Added",
                          "--amount", "5", "--due", "monthly:9"]) == 0
        return True

    monkeypatch.setattr(cli, "confirm", confirm_after_other_writer)
    code, out, err = run("pay", "rent")
    names = [b["name"] for b in load(datafile)["bills"]]
    assert "Added" in names
    assert code == 1 and "changed" in err
    assert load(datafile)["bills"][0]["payments"] == []


def test_s_court_reminder_on_need_and_monthly_and_ics(run, tmp_path):
    for argv in (["need", "--payday", "2026-12-30"], ["monthly"]):
        code, out, _ = run("--no-notice", *argv)
        assert "court clerk" in out
    p = tmp_path / "c.ics"
    run("export", "--format", "ics", "--out", str(p))
    text = p.read_text().replace("\r\n ", "")
    ev = text.split("BEGIN:VEVENT")
    court = next(e for e in ev if "Court payment plan" in e)
    assert "court clerk" in court


# --------------------------------------------------- state machine audit


def test_f_pay_on_settled_period_refused_and_file_stays_loadable(run, datafile):
    assert run("pay", "rent", "--amount", "1000", "--yes")[0] == 0
    before = datafile.read_text()
    code, _, err = run("pay", "rent", "--for", "2026-12-01", "--yes")
    assert code == 1 and "paid in full" in err
    assert datafile.read_text() == before
    assert load(datafile)["bills"][0]["payments"][0]["amount"] == "1000.00"


def test_f_overpayment_needs_explicit_flag(run, datafile):
    code, _, err = run("pay", "rent", "--amount", "2000", "--yes")
    assert code == 1 and "--overpay" in err and load(datafile)["bills"][0]["payments"] == []
    code, out, _ = run("pay", "rent", "--amount", "2000", "--overpay", "--yes")
    assert code == 0 and "credit" in out.lower()


def test_f_amount_edit_does_not_rewrite_settled_history(run, datafile):
    assert run("pay", "rent", "--amount", "1000", "--yes")[0] == 0
    assert run("edit", "rent", "--amount", "1100", "--yes")[0] == 0
    _, out, _ = run("upcoming", "--days", "40")
    assert "OVERDUE" not in out
    assert "2027-01-01" in out and "$1,100.00" in out


def test_f_amount_edit_effective_date(run, datafile):
    code, _, err = run("edit", "rent", "--amount", "1100", "--effective", "2026-12-01", "--yes")
    # no payments yet: replacing the current schedule in place is allowed
    assert code == 0
    assert run("pay", "rent", "--amount", "1100", "--yes")[0] == 0
    code, _, err = run("edit", "rent", "--amount", "1200", "--effective", "2026-12-01", "--yes")
    assert code == 1 and "after" in err


def test_f_due_edit_keeps_payments_attached(run, datafile):
    assert run("pay", "rent", "--amount", "1000", "--yes")[0] == 0
    assert run("edit", "rent", "--due", "monthly:15", "--effective", "2027-01-01", "--yes")[0] == 0
    _, out, _ = run("upcoming", "--days", "14")
    assert "2026-12-15" not in out  # the old rule still applies before the effective date
    assert "OVERDUE" not in out     # December stays paid
    _, out, _ = run("upcoming", "--days", "45")
    assert "2027-01-15" in out and "2027-01-01" not in out
    assert [b for b in load(datafile)["bills"] if b["id"] == "rent"][0]["revisions"]


def test_f_orphan_payment_rejected_on_load():
    with pytest.raises(BillsError, match="not a due date"):
        bill(payments=[{"date": "2026-02-02", "amount": "10", "for": "2026-02-05"}])


def test_f_start_cannot_hide_a_payment(run, datafile):
    assert run("pay", "rent", "--amount", "1000", "--yes")[0] == 0
    code, _, err = run("edit", "rent", "--start", "2026-12-20", "--yes")
    assert code == 1 and "payment" in err


def test_f_reactivation_does_not_invent_overdue_history(run, datafile):
    assert run("edit", "gym", "--due", "monthly:5", "--yes")[0] == 0
    code, _, _ = run("edit", "gym", "--active", "--yes", today="2027-03-02")
    assert code == 0
    _, out, _ = run("upcoming", "--days", "3", today="2027-03-02")
    gym = [l for l in out.splitlines() if "Gym" in l]
    assert len(gym) == 1 and "2027-03-05" in gym[0] and "OVERDUE" not in gym[0]


def test_f_deactivate_then_reactivate_records_pause(run, datafile):
    assert run("edit", "rent", "--no-active", "--yes", today="2026-12-10")[0] == 0
    assert run("edit", "rent", "--active", "--yes", today="2027-02-20")[0] == 0
    r = [b for b in load(datafile)["bills"] if b["id"] == "rent"][0]
    assert r["pauses"] == [{"from": "2026-12-10", "until": "2027-02-20"}]
    assert r["active"] is True and "inactive_since" not in r or r["inactive_since"] is None


def test_f_pay_on_inactive_bill_refused(run):
    code, _, err = run("pay", "gym", "--yes")
    assert code == 1 and "inactive" in err


def test_f_autopay_past_date_is_not_called_overdue(run):
    _, out, _ = run("upcoming", "--days", "1", today="2026-12-12")
    loan = next(l for l in out.splitlines() if "Student loan" in l)
    assert "OVERDUE" not in loan and "autopay" in loan.lower()
    assert "Overdue: $1,000.00 across 1 item(s)." in out
    assert "not confirmed" in out


def test_f_start_is_required_on_load():
    with pytest.raises(BillsError, match="start"):
        normalize({"bills": [{"name": "A", "amount": "1", "due": {"type": "monthly", "day": 1}}]})


def test_f_silent_truncation_is_an_error():
    b = bill(start="0100-01-01")
    with pytest.raises(BillsError, match="too many"):
        due_dates(b, date(100, 1, 1), date(2026, 12, 1))


def test_f_payments_record_when_they_were_logged(run, datafile):
    assert run("pay", "rent", "--amount", "1000", "--yes")[0] == 0
    p = load(datafile)["bills"][0]["payments"][0]
    assert p["logged_at"].endswith("Z") and len(p["logged_at"]) == 20
    _, out, _ = run("export", "--format", "csv", "--what", "payments", "--out", "-")
    assert "logged_at" in out.splitlines()[0]


def test_f_backdated_payment_is_flagged(run):
    code, out, _ = run("pay", "rent", "--amount", "1000", "--date", "2026-10-01", "--yes")
    assert code == 0 and "backdat" in out.lower()


def test_f_list_marks_finished_one_time_bills(run):
    assert run("edit", "gym", "--active", "--yes")[0] == 0
    assert run("pay", "gym", "--for", "2027-01-05", "--amount", "30", "--yes")[0] == 0
    _, out, _ = run("list", "--all")
    gym = next(l for l in out.splitlines() if l.startswith("gym"))
    assert "done" in gym


def test_f_check_warns_about_bills_that_are_never_due(run, datafile):
    assert run("add", "--name", "Never", "--amount", "5", "--due", "once:2026-01-01")[0] == 0
    code, out, _ = run("check")
    assert code == 0 and "never due" in out.lower()


def test_s_concurrent_writers_do_not_lose_updates(datafile):
    import subprocess
    import sys

    env = dict(os.environ, PYTHONPATH=str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
    procs = [
        subprocess.Popen(
            [sys.executable, "-m", "dagztagz_bills", "--file", str(datafile), "--today", "2026-12-02",
             "add", "--name", f"Parallel {i}", "--amount", "5", "--due", "monthly:9"],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        for i in range(12)
    ]
    for p in procs:
        p.wait()
        assert p.returncode == 0, p.stderr.read()
    names = [b["name"] for b in load(datafile)["bills"]]
    assert sum(n.startswith("Parallel") for n in names) == 12
    assert stat.S_IMODE(datafile.with_name(datafile.name + ".lock").stat().st_mode) == 0o600


def test_s_symlinked_data_file_keeps_its_link(run, tmp_path):
    real = tmp_path / "vault" / "real.json"
    real.parent.mkdir()
    link = tmp_path / "link.json"
    assert run("init", file=real)[0] == 0
    link.symlink_to(real)
    assert run("add", "--name", "A", "--amount", "1", "--due", "monthly:1", file=link)[0] == 0
    assert link.is_symlink()
    assert [b["name"] for b in load(real)["bills"]] == ["A"]


def test_f_deletes_need_an_exact_name(run, datafile):
    before = datafile.read_text()
    code, _, err = run("remove", "ren", "--yes")  # partial match of "Rent"
    assert code == 1 and "exact" in err and datafile.read_text() == before
    code, _, err = run("unpay", "ren", "--yes")
    assert code == 1 and "exact" in err


def test_s_gitignore_covers_data_files_but_not_examples():
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    if not (root / ".git").exists():
        pytest.skip("not a git checkout")

    def ignored(p):
        return subprocess.run(["git", "check-ignore", "-q", p], cwd=root).returncode == 0

    for p in ("bills.json", "my-bills.yaml", "private/x.json", "out.ics", "export.csv", "bills.json.lock"):
        assert ignored(p), p
    for p in ("examples/bills.example.json", "examples/bills.example.yaml"):
        assert not ignored(p), p
