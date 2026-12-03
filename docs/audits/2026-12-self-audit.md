# Self-audit, December 2026 (v0.1.0)

> **Superseded in part.** This is the first, smaller self-audit, written at v0.1.0. A fuller security audit and a state-machine audit followed, and v0.2.0 fixed most of what they found. Where this page and those reports differ, they win. See [2026-12-security-audit.md](2026-12-security-audit.md) and [2026-12-state-machine-audit.md](2026-12-state-machine-audit.md). Statements below that v0.2.0 changed are marked **(changed in 0.2.0)**.

Scope: the code in `src/dagztagz_bills/` at v0.1.0. This is a self-audit by the authors. It is not an independent review, a certification, or legal or financial sign-off. Each item below says how it was checked.

## What the tool is trying to protect

1. Your bill data stays on your machine.
2. The tool does not collect numbers that could be used to access an account or identify you (account, card, routing, SSN).
3. Totals and dates match the rules in this document, so you are not misled by the tool.
4. You do not lose data by a slip of the finger.

## Threat model

| Threat | In scope | Mitigation | Checked by |
|--------|----------|------------|------------|
| Program sends data off the machine | Yes | No network, subprocess, or mail code in the source | Read the source. `test_no_network_imports` fails on a banned import |
| Another local user reads the data file | Yes | File `0600`, new directory `0700`, `check` warns on looser modes | `test_file_mode_and_check` |
| Sensitive numbers typed into free text | Yes | Pattern filter on name, notes, and payment notes, at add, pay, edit, and on every load | `tests/test_guards.py`, `test_check_catches_hand_edited_sensitive_text` |
| Accidental payment, edit, or delete | Yes | Summary plus typed `YES` (or `--yes`) for `pay`, `unpay`, `edit`, `remove` | `test_pay_requires_yes`, `test_remove_requires_yes_and_unpay`, `test_edit_gated_and_confirm_flag` |
| Spreadsheet formula injection through CSV | Yes | Cells starting with `=`, `+`, `-`, `@`, tab, or CR get a leading quote | `test_export_csv_variants_and_formula_guard` |
| Half-written data file after a crash | Yes | Write to a temp file, fsync, then rename over the old file | Read `core.save` |
| Wrong due date math (month ends, leap day, year change) | Yes | Day is clamped to the month's last day | `tests/test_core.py` |
| Someone with your device, backups, or account reads the file | No | Not mitigated. The file is plain text | n/a |
| A malicious data file | Partly | JSON via the standard parser, YAML via `safe_load`, then schema validation. Loops are bounded | `tests/test_core.py` (`normalize` rejections) |

## Known limits, stated plainly

**The sensitive-number filter is a heuristic. (changed in 0.2.0: it now also folds look-alike digits and separators.)**
- It refuses a run of 8 or more digits (spaces and hyphens allowed between digits), and anything shaped like an SSN. ISO dates and US dates are ignored first.
- It allows: a number of 7 digits or fewer (`1234567`), numbers broken up by other characters (`(555) 123-4567`, `1,234,5678,90`), digits spelled as words, and letter-and-digit codes (`A1B2C3D4E5F6`).
- It also refuses some harmless text, such as a 10-digit phone number or a long reference number. That is intended. The error says to keep only the last 4 digits.
- It checks `name`, `notes`, and payment `note`. It does not check the `id` of a hand-edited file or any field outside those three.
- Probed by hand during this audit: `acct 12345678` refused, `acct 1234567` allowed, `5551234567` refused, `(555) 123-4567` allowed, `A1B2C3D4E5F6` allowed.

**The data file is plain text.** `0600` protects it from other users of the same computer. It does not protect it from root, a stolen or unlocked device, backups, or a synced folder (Dropbox, iCloud, and similar). Use disk encryption.

**Calendar files copy your data.** The `.ics` file holds bill names, amounts, and notes. Importing it into a cloud calendar puts that data in that calendar's service. Phone alarms in the file fire at 9:00 local time, three days before and on the day. Whether your calendar app honors alarms from imported files depends on the app.

**No locking. (changed in 0.2.0: writers take a file lock and a stale confirmation is refused.)** Each command reads the file, changes it in memory, and writes it back. Two commands running at the same moment can lose one change (last writer wins). The tool is meant for one person at one terminal.

**Symlinks. (changed in 0.2.0: a symlinked data file is followed and the link kept. Exports never follow a symlink.)** If `--file` points at a symlink, the first save replaces the symlink with a regular file. The file the link pointed to is left as it was. Checked by hand during this audit.

**`--yes` and the YES gate.** The gate prevents slips. A script that passes `--yes` skips it. `--today` changes what the tool treats as today. It is for testing.

**Dates and money.**
- Due dates are not moved for weekends or holidays.
- No interest, late fees, grace periods, or legal deadlines are computed.
- Overdue is counted only from each bill's `start` date, which defaults to the day you added the bill. Earlier history is not guessed.
- A payment applies to one due date. An overpayment is recorded but not carried to the next due date. The `pay` summary warns when that would happen.
- "Today" is the computer's local date.
- Amounts use fixed-point decimals with two places. Amounts are US-dollar styled in output. No currency is stored.
- A bill is "unconfirmed" only if you mark it. The tool cannot tell that a date is a guess.

**The payment log is not evidence.** It is a plain list that you can edit by hand. It has no signature, no hash chain, and no timestamp from a third party. Do not present it as proof of payment.

**Unchecked at this time.** No fuzzing. No test on Windows or macOS (the file mode checks assume a POSIX system). The test suite was run on Python 3.13 and 3.10.22 (46 tests, all passing) on Linux only.

## Compliance posture

The design choices below are data minimization and local processing. This is an engineering description, not a legal opinion, not a certification, and not a statement that the tool meets any specific law.

- No bank connections, no account or card or SSN fields, no network, no telemetry.
- No credit-score, debt-settlement, or debt-relief features or claims.
- A one-line notice (organizing tool, not financial, legal, tax, or debt-relief advice, confirm court-ordered payments with the clerk) prints under every report, and `dagztagz-bills notice` prints the longer version. `--no-notice` hides the one-line footer. It does not hide the court-clerk line printed after a court/legal item.

## Follow-ups

- Optional file locking.
- Optional encrypted data file.
- A tighter filter for groups of 4 to 7 digits next to words like "account" or "routing".

To report a problem, see [SECURITY.md](../../SECURITY.md).
